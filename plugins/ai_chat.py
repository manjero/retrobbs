from common import turbo56k as TT
from common.style import bbsstyle
from common import filetools as FT
from common.helpers import formatX, crop, text_displayer
from common.connection import Connection
from common.bbsdebug import _LOG

import requests
import json
import os
import time
from unicodedata import normalize

##################
# Plugin setup
##################
def setup():
    fname = "AI_CHAT"
    parpairs = []
    return (fname, parpairs)


##############################
# Plugin callable function
##############################
def plugFunction(conn: Connection):
    # Geometry and style
    scwidth, scheight = conn.encoder.txt_geo
    acolors = conn.templates.GetStyle('ai/default')
    TxTtag = f'<INK c={acolors.TxtColor}>'

    # Config from config.ini [PLUGINS]
    plugopts = getattr(conn.bbs, 'PlugOptions', {})
    ai_url = plugopts.get('ai_server_url', '').rstrip('/')
    ai_key = plugopts.get('ai_api_key', '')
    stream_enabled = plugopts.get('ai_streaming', 'false').lower() in ('1','true','yes')

    # Prepare storage directory for persisted threads
    data_dir = os.path.join('data', 'ai_threads')
    try:
        os.makedirs(data_dir, exist_ok=True)
    except Exception as e:
        _LOG(f'AI_CHAT: could not create data dir: {e}', id=getattr(conn,'id',None), v=1)

    def user_key():
        # Prefer a stable identifier if available
        u = getattr(conn, 'addr', None) or getattr(conn, 'user', None) or getattr(conn, 'id', None)
        if u is None:
            u = 'unknown'
        # stringify and sanitize
        return str(u).replace(':','_').replace('/','_')

    def threads_path():
        return os.path.join(data_dir, f'{user_key()}.json')

    def load_threads():
        path = threads_path()
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as fh:
                    return json.load(fh)
            except Exception as e:
                _LOG(f'AI_CHAT: failed to load threads: {e}', id=getattr(conn,'id',None), v=1)
        return {}

    def save_threads(threads):
        path = threads_path()
        try:
            with open(path, 'w', encoding='utf-8') as fh:
                json.dump(threads, fh, ensure_ascii=False, indent=2)
        except Exception as e:
            _LOG(f'AI_CHAT: failed to save threads: {e}', id=getattr(conn,'id',None), v=1)

    def api_headers():
        h = {'User-Agent': 'RetroBBS-AI/0.1', 'Content-Type': 'application/json'}
        if ai_key:
            h['Authorization'] = f'Bearer {ai_key}'
        return h

    def post_initial(prompt):
        if not ai_url:
            raise RuntimeError('AI server URL not configured')
        url = ai_url + '/api/v1/user/chat'
        payload = {'prompt': prompt}
        try:
            resp = requests.post(url, json=payload, headers=api_headers(), timeout=15)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            _LOG(f'AI_CHAT POST initial error: {e}', id=getattr(conn,'id',None), v=1)
            raise

    def post_resume(thread_id, prompt):
        if not ai_url:
            raise RuntimeError('AI server URL not configured')
        url = f"{ai_url}/api/v1/user/threads/{thread_id}/resume"
        payload = {'prompt': prompt}
        try:
            if stream_enabled:
                return requests.post(url, json=payload, headers=api_headers(), timeout=60, stream=True)
            else:
                resp = requests.post(url, json=payload, headers=api_headers(), timeout=15)
                resp.raise_for_status()
                return resp
        except Exception as e:
            _LOG(f'AI_CHAT POST resume error: {e}', id=getattr(conn,'id',None), v=1)
            raise

    def extract_message(resp_json):
        # Attempt common locations for message text
        if not resp_json:
            return ''
        if isinstance(resp_json, dict):
            if 'message' in resp_json:
                m = resp_json.get('message')
                if isinstance(m, dict):
                    return m.get('content') or m.get('text') or ''
                return m
            # nested data
            if 'data' in resp_json:
                d = resp_json.get('data')
                if isinstance(d, dict):
                    return d.get('message') or d.get('content') or ''
        return ''

    def show_header(title='AI Chat'):
        conn.SendTML(f'<WINDOW top=0 bottom={scheight-1}><CLR><CURSOR><INK c={acolors.HlColor}>' + crop(title, scwidth, conn.encoder.ellipsis))
        # separator
        if conn.encoder.features.get('cursor', False):
            conn.SendTML(f'{TxTtag}<AT x=0 y=2>')
        if conn.encoder.txt_geo[0] > 32:
            conn.SendTML('\n')

    back = conn.encoder.decode(conn.encoder.back)

    # thread interactive closure uses outer-scope helpers and conn
    def thread_interactive(thread_id, threads):
        while True:
            show_header(f'Thread: {threads.get(thread_id,{}).get("title","(untitled)")}')
            conn.SendTML('<BR>Enter message (<BACK> to return):<BR>')
            prompt_chars = "".join([chr(i) for i in range(32, 127)])
            user_msg = conn.encoder.decode(conn.ReceiveStr(prompt_chars, 1000, False))
            if conn.connected == False:
                return
            if user_msg == back:
                return
            conn.SendTML('<SPINNER>')
            try:
                if stream_enabled:
                    resp = post_resume(thread_id, user_msg)
                    # stream lines as they arrive
                    if hasattr(resp, 'iter_lines'):
                        acc = ''
                        for raw in resp.iter_lines(decode_unicode=True):
                            if not raw:
                                continue
                            line = raw.decode() if isinstance(raw, bytes) else raw
                            # strip SSE prefix if present
                            if line.startswith('data:'):
                                chunk = line[5:].lstrip()
                            else:
                                chunk = line
                            # send chunk to client
                            try:
                                conn.SendTML(f'{TxTtag}{crop(chunk, scwidth)}')
                            except Exception:
                                pass
                            acc += chunk
                        # try to parse accumulated JSON if applicable
                        try:
                            parsed = json.loads(acc)
                            message = extract_message(parsed)
                        except Exception:
                            message = acc
                    else:
                        message = ''
                else:
                    resp = post_resume(thread_id, user_msg)
                    # resp is requests.Response
                    if resp is None:
                        message = ''
                    elif isinstance(resp, requests.Response):
                        try:
                            j = resp.json()
                            message = extract_message(j)
                        except Exception:
                            message = resp.text
                    else:
                        # fallback
                        message = str(resp)

                # update thread metadata and persist
                threads.setdefault(thread_id, {})
                threads[thread_id]['last_message'] = normalize('NFKC', message)
                threads[thread_id]['title'] = threads[thread_id].get('title') or crop(message, scwidth-10)
                threads[thread_id]['created_at'] = threads[thread_id].get('created_at', time.time())
                save_threads(threads)

                # display final message
                display_lines = formatX(normalize('NFKC', message), scwidth)
                conn.SendTML(f'<WINDOW top=0 bottom={scheight}>')
                conn.SendTML(conn.templates.GetTemplate('main/navbar', **{'pages':'F1/F3','crsr':'a/z','barline':scheight-1,'st':acolors}))
                conn.SendTML(f'<WINDOW top=2 bottom={scheight-2}>')
                text_displayer(conn, display_lines, scheight-3, acolors)

            except Exception as e:
                conn.SendTML('<RED>Could not contact AI server.<BR>')
                _LOG(f'AI_CHAT thread resume error: {e}', id=getattr(conn,'id',None), v=1)
                return

    # Main plugin menu loop
    loop = True
    while loop == True:
        threads = load_threads()
        show_header(conn.bbs.name if hasattr(conn.bbs,'name') else 'AI Chat')
        conn.SendTML('<BR>Threads:<BR><BR>')
        keys = ''
        idx = 0
        mapping = []
        for tid, meta in sorted(threads.items(), key=lambda x: x[1].get('created_at', 0), reverse=True):
            if idx >= 26:
                break
            key = chr(ord('a') + idx)
            title = meta.get('title') or f'Thread {tid}'
            conn.SendTML(f'<INK c={acolors.PbColor}>[<INK c={acolors.PtColor}>{key}<INK c={acolors.PbColor}>]{TxTtag}{crop(title, scwidth-6)}<BR>')
            keys += key
            mapping.append((key, tid))
            idx += 1

        conn.SendTML(f'<INK c={acolors.PbColor}>[<INK c={acolors.PtColor}><BACK><INK c={acolors.PbColor}>]{TxTtag}Previous menu<BR>')
        keys += back + conn.encoder.nl
        conn.SendTML('<BR>n) New thread<BR>Please select:')
        keys += 'n'

        sel = conn.ReceiveKey(keys)
        if sel == back:
            loop = False
            break
        if sel == 'n':
            conn.SendTML('<SPINNER>')
            conn.SendTML('<BR>Prompt: ')
            prompt_chars = "".join([chr(i) for i in range(32, 127)])
            prompt = conn.encoder.decode(conn.ReceiveStr(prompt_chars, 200, False))
            if prompt == back or not prompt:
                continue
            try:
                resp_json = post_initial(prompt)
                thread_id = resp_json.get('thread_id') or resp_json.get('id') or (resp_json.get('data',{}) or {}).get('thread_id')
                message = extract_message(resp_json)
                if not thread_id:
                    thread_id = str(int(time.time()*1000))
                threads[thread_id] = {'title': crop(prompt, scwidth-10), 'last_message': normalize('NFKC', message), 'created_at': time.time()}
                save_threads(threads)
                display_lines = formatX(normalize('NFKC', message), scwidth)
                conn.SendTML(f'<WINDOW top=0 bottom={scheight}>')
                conn.SendTML(conn.templates.GetTemplate('main/navbar', **{'pages':'F1/F3','crsr':'a/z','barline':scheight-1,'st':acolors}))
                conn.SendTML(f'<WINDOW top=2 bottom={scheight-2}>')
                text_displayer(conn, display_lines, scheight-3, acolors)
                thread_interactive(thread_id, threads)
            except Exception as e:
                conn.SendTML('<RED>Could not contact AI server.<BR>')
                _LOG(f'AI_CHAT create thread error: {e}', id=getattr(conn,'id',None), v=1)
            continue

        # selection of existing thread
        try:
            i = keys.index(sel)
            chosen = mapping[i]
            thread_id = chosen[1]
            thread_interactive(thread_id, threads)
        except Exception:
            continue

    conn.SendTML(f'<WINDOW top=0 bottom={scheight-1}>')
