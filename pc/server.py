# -*- coding: utf-8 -*-
"""JM 스튜디오 - 내 PC에서 돌아가는 검수 캔버스 서버.
파이썬 기본 기능만 사용합니다(추가 설치 없음). 이 PC 안에서만 접속됩니다(127.0.0.1)."""
import base64, json, os, random, re, shutil, sys, threading, time, uuid, webbrowser
import urllib.request, urllib.error, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, 'data')
IMG = os.path.join(DATA, 'images')
TRASH = os.path.join(DATA, 'trash')
WF = os.path.join(ROOT, 'workflows')
PROJ = os.path.join(DATA, 'projects')
STATE = os.path.join(DATA, 'canvas.json')
SETTINGS = os.path.join(DATA, 'settings.json')
PORT = int(os.environ.get('JM_PORT', '8765'))
for d in (DATA, IMG, TRASH, WF, PROJ):
    os.makedirs(d, exist_ok=True)

DEFAULTS = {
    'comfy_url': 'http://127.0.0.1:8188', 'ollama_url': 'http://127.0.0.1:11434',
    'vision_provider': 'ollama', 'ollama_model': '', 'text_model': '', 'anthropic_model': 'claude-sonnet-5-5', 'anthropic_key': '',
    'checkpoint': '', 'upscaler': '', 'steps': 28, 'cfg': 6.5, 'sampler': 'dpmpp_2m', 'scheduler': 'karras',
    'negative': 'low quality, blurry, deformed, extra fingers, watermark, text',
}
LOCK = threading.Lock()
JOBS = {}
PID_RE = re.compile(r'^[a-z0-9]{6,24}$')
FILE_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}\.(png|jpg|webp|gif|mp4|webm)$')
VIDEO_EXT = ('mp4', 'webm')
CTYPE = {'png': 'image/png', 'jpg': 'image/jpeg', 'webp': 'image/webp', 'gif': 'image/gif', 'mp4': 'video/mp4', 'webm': 'video/webm'}


def load_json(path, default):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False)
    if os.path.exists(path):
        try:
            shutil.copyfile(path, path + '.bak')
        except Exception:
            pass
    os.replace(tmp, path)


def settings():
    s = dict(DEFAULTS)
    s.update({k: v for k, v in load_json(SETTINGS, {}).items() if k in DEFAULTS})
    return s


def public_settings():
    s = settings()
    s['has_key'] = bool(s.pop('anthropic_key', ''))
    return s


def http(url, data=None, headers=None, timeout=30, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def http_json(url, obj=None, headers=None, timeout=30):
    h = {'Content-Type': 'application/json'}
    h.update(headers or {})
    raw = http(url, None if obj is None else json.dumps(obj).encode('utf-8'), h, timeout)
    return json.loads(raw.decode('utf-8'))


def sniff(b):
    if b[:8] == b'\x89PNG\r\n\x1a\n':
        return 'png'
    if b[:3] == b'\xff\xd8\xff':
        return 'jpg'
    if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
        return 'webp'
    if b[:6] in (b'GIF87a', b'GIF89a'):
        return 'gif'
    if b[4:8] == b'ftyp':
        return 'mp4'
    if b[:4] == b'\x1a\x45\xdf\xa3':
        return 'webm'
    return None


def sample_files():
    """홈 샘플(kv_samples.json)에 걸린 파일 이름들. 보관함에서 지워지지 않게 지킨다."""
    v = load_json(os.path.join(DATA, 'kv_samples.json'), None)
    out = set()
    if isinstance(v, dict):
        items = list(v.get('hero') or []) + list(v.get('gallery') or []) + list((v.get('slots') or {}).values())
        for it in items:
            if isinstance(it, dict) and isinstance(it.get('file'), str):
                out.add(it['file'])
    return out


def store_image(b):
    ext = sniff(b)
    if not ext:
        raise ValueError('이미지·영상 파일이 아닙니다 (png, jpg, webp, gif, mp4, webm만 가능)')
    name = uuid.uuid4().hex[:16] + '.' + ext
    with open(os.path.join(IMG, name), 'wb') as f:
        f.write(b)
    return name


# ---------------- 프로젝트 ----------------
def load_proj(path):
    """프로젝트 파일 읽기. 손상됐으면 직전 저장본(.bak)으로 되살린다."""
    d = load_json(path, None)
    if isinstance(d, dict):
        return d
    b = load_json(path + '.bak', None)
    if isinstance(b, dict):
        b['recovered'] = True
        return b
    return None


def ppath(pid):
    if not isinstance(pid, str) or not PID_RE.match(pid):
        raise ValueError('프로젝트를 찾지 못했습니다')
    return os.path.join(PROJ, pid + '.json')


def new_project(name, state=None):
    pid = uuid.uuid4().hex[:12]
    now = int(time.time() * 1000)
    save_json(ppath(pid), {'name': str(name)[:80] or '새 프로젝트', 'created': now, 'updated': now, 'state': state})
    return pid


def all_projects():
    out = []
    for fn in os.listdir(PROJ):
        if fn.endswith('.json') and PID_RE.match(fn[:-5]):
            d = load_proj(os.path.join(PROJ, fn))
            if isinstance(d, dict):
                out.append((fn[:-5], d))
    out.sort(key=lambda x: -(x[1].get('updated') or 0))
    return out


def node_imgs(d):
    st = d.get('state') or {}
    return [n for n in (st.get('nodes') or []) if isinstance(n, dict) and isinstance(n.get('asset'), str)]


def migrate():
    if all_projects():
        return
    old = load_json(STATE, None)
    new_project('첫 프로젝트', old if isinstance(old, dict) else None)
    if os.path.exists(STATE):
        try:
            os.replace(STATE, STATE + '.migrated')
        except Exception:
            pass


# ---------------- ComfyUI ----------------
def comfy(path):
    return settings()['comfy_url'].rstrip('/') + path


def comfy_list(node, field):
    try:
        info = http_json(comfy('/object_info/' + node), timeout=4)
        spec = info[node]['input']['required'][field]
        if isinstance(spec[0], (list, tuple)):
            return [str(x) for x in spec[0]]
        if len(spec) > 1 and isinstance(spec[1], dict) and isinstance(spec[1].get('options'), list):
            return [str(x) for x in spec[1]['options']]
        return []
    except Exception:
        return None


def comfy_upload(name, b):
    bd = '----jm' + uuid.uuid4().hex
    body = b''.join([
        ('--%s\r\nContent-Disposition: form-data; name="image"; filename="%s"\r\nContent-Type: application/octet-stream\r\n\r\n' % (bd, name)).encode(), b, b'\r\n',
        ('--%s\r\nContent-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n--%s--\r\n' % (bd, bd)).encode()])
    r = json.loads(http(comfy('/upload/image'), body, {'Content-Type': 'multipart/form-data; boundary=' + bd}, 60).decode('utf-8'))
    sub = r.get('subfolder') or ''
    return (sub + '/' if sub else '') + r['name']


def fill(obj, vals):
    """사용자 워크플로의 %이름% 자리를 값으로 바꿉니다."""
    if isinstance(obj, dict):
        return {k: fill(v, vals) for k, v in obj.items()}
    if isinstance(obj, list):
        return [fill(v, vals) for v in obj]
    if isinstance(obj, str):
        if obj in vals:
            return vals[obj]
        for k, v in vals.items():
            if k in obj:
                obj = obj.replace(k, str(v))
    return obj


def custom_wf(name, vals):
    p = os.path.join(WF, name + '.json')
    if not os.path.exists(p):
        return None
    return fill(load_json(p, None), vals)


def need_ckpt(s):
    if s['checkpoint']:
        return s['checkpoint']
    lst = comfy_list('CheckpointLoaderSimple', 'ckpt_name') or []
    if not lst:
        raise RuntimeError('ComfyUI에서 쓸 수 있는 체크포인트 모델을 찾지 못했습니다. 설정에서 모델을 고르거나 workflows 폴더에 내 워크플로를 넣어 주세요.')
    return lst[0]


def wf_gen(s, p):
    seed = random.randint(1, 2**48)
    vals = {'%PROMPT%': p['prompt'], '%NEGATIVE%': p.get('negative') or s['negative'], '%WIDTH%': int(p['width']), '%HEIGHT%': int(p['height']),
            '%COUNT%': int(p['count']), '%SEED%': seed, '%STEPS%': int(s['steps']), '%CFG%': float(s['cfg'])}
    c = custom_wf('gen', vals)
    if c:
        return c
    return {
        '1': {'class_type': 'CheckpointLoaderSimple', 'inputs': {'ckpt_name': need_ckpt(s)}},
        '2': {'class_type': 'CLIPTextEncode', 'inputs': {'text': vals['%PROMPT%'], 'clip': ['1', 1]}},
        '3': {'class_type': 'CLIPTextEncode', 'inputs': {'text': vals['%NEGATIVE%'], 'clip': ['1', 1]}},
        '4': {'class_type': 'EmptyLatentImage', 'inputs': {'width': vals['%WIDTH%'], 'height': vals['%HEIGHT%'], 'batch_size': vals['%COUNT%']}},
        '5': {'class_type': 'KSampler', 'inputs': {'seed': seed, 'steps': vals['%STEPS%'], 'cfg': vals['%CFG%'], 'sampler_name': s['sampler'], 'scheduler': s['scheduler'],
                                                   'denoise': 1.0, 'model': ['1', 0], 'positive': ['2', 0], 'negative': ['3', 0], 'latent_image': ['4', 0]}},
        '6': {'class_type': 'VAEDecode', 'inputs': {'samples': ['5', 0], 'vae': ['1', 2]}},
        '7': {'class_type': 'SaveImage', 'inputs': {'filename_prefix': 'JM/gen', 'images': ['6', 0]}},
    }


def wf_edit(s, p, image, mask):
    seed = random.randint(1, 2**48)
    neg = (p.get('negative') or s['negative'] or '')
    if p.get('neg_extra'):
        neg = (neg + ', ' if neg else '') + str(p['neg_extra'])[:300]
    vals = {'%PROMPT%': p['prompt'], '%NEGATIVE%': neg, '%IMAGE%': image, '%MASK%': mask,
            '%DENOISE%': float(p.get('denoise', 0.75)), '%SEED%': seed, '%STEPS%': int(s['steps']), '%CFG%': float(s['cfg'])}
    c = custom_wf('edit', vals)
    if c:
        return c
    cnt = max(1, min(4, int(p.get('count') or 1)))
    cr = p.get('crop') if isinstance(p.get('crop'), dict) else None
    try:
        cx, cy, cw, ch = [int(cr[k]) for k in ('x', 'y', 'w', 'h')] if cr else (0, 0, 0, 0)
    except Exception:
        cr = None
    if cr and (cw < 64 or ch < 64 or cx < 0 or cy < 0):
        cr = None
    w = {
        '1': {'class_type': 'CheckpointLoaderSimple', 'inputs': {'ckpt_name': need_ckpt(s)}},
        '2': {'class_type': 'CLIPTextEncode', 'inputs': {'text': vals['%PROMPT%'], 'clip': ['1', 1]}},
        '3': {'class_type': 'CLIPTextEncode', 'inputs': {'text': vals['%NEGATIVE%'], 'clip': ['1', 1]}},
        '4': {'class_type': 'LoadImage', 'inputs': {'image': image}},
        '5': {'class_type': 'LoadImageMask', 'inputs': {'image': mask, 'channel': 'red'}},
    }
    if cr:   # 고칠 곳 주변만 잘라 1024 크기로 키워 다시 그린다 (세부가 덜 뭉개짐)
        k = 1024.0 / max(cw, ch)
        W2, H2 = max(64, int(round(cw * k / 8)) * 8), max(64, int(round(ch * k / 8)) * 8)
        w['12'] = {'class_type': 'ImageCrop', 'inputs': {'image': ['4', 0], 'width': cw, 'height': ch, 'x': cx, 'y': cy}}
        w['13'] = {'class_type': 'CropMask', 'inputs': {'mask': ['5', 0], 'x': cx, 'y': cy, 'width': cw, 'height': ch}}
        img, msk, side = ['12', 0], ['13', 0], min(cw, ch)
    else:
        img, msk, side = ['4', 0], ['5', 0], 1024
    g = max(4, min(32, int(side * 0.02)))
    w['14'] = {'class_type': 'GrowMask', 'inputs': {'mask': msk, 'expand': g, 'tapered_corners': True}}
    # 붙일 때 쓸 부드러운 가장자리 마스크 (칼로 자른 티가 나지 않게)
    w['23'] = {'class_type': 'MaskToImage', 'inputs': {'mask': ['14', 0]}}
    w['24'] = {'class_type': 'ImageBlur', 'inputs': {'image': ['23', 0], 'blur_radius': max(3, min(31, g)), 'sigma': max(1.0, g / 2.0)}}
    w['25'] = {'class_type': 'ImageToMask', 'inputs': {'image': ['24', 0], 'channel': 'red'}}
    if cr:
        w['16'] = {'class_type': 'ImageScale', 'inputs': {'image': img, 'upscale_method': 'lanczos', 'width': W2, 'height': H2, 'crop': 'disabled'}}
        w['18'] = {'class_type': 'ImageScale', 'inputs': {'image': ['23', 0], 'upscale_method': 'bilinear', 'width': W2, 'height': H2, 'crop': 'disabled'}}
        w['19'] = {'class_type': 'ImageToMask', 'inputs': {'image': ['18', 0], 'channel': 'red'}}
        enc_img, enc_mask = ['16', 0], ['19', 0]
    else:
        enc_img, enc_mask = img, ['14', 0]
    w['6'] = {'class_type': 'VAEEncode', 'inputs': {'pixels': enc_img, 'vae': ['1', 2]}}
    w['7'] = {'class_type': 'SetLatentNoiseMask', 'inputs': {'samples': ['6', 0], 'mask': enc_mask}}
    lat = ['7', 0]
    if cnt > 1:
        w['20'] = {'class_type': 'RepeatLatentBatch', 'inputs': {'samples': ['7', 0], 'amount': cnt}}
        lat = ['20', 0]
    w['8'] = {'class_type': 'KSampler', 'inputs': {'seed': seed, 'steps': vals['%STEPS%'], 'cfg': vals['%CFG%'], 'sampler_name': s['sampler'], 'scheduler': s['scheduler'],
                                                   'denoise': vals['%DENOISE%'], 'model': ['1', 0], 'positive': ['2', 0], 'negative': ['3', 0], 'latent_image': lat}}
    w['9'] = {'class_type': 'VAEDecode', 'inputs': {'samples': ['8', 0], 'vae': ['1', 2]}}
    out = ['9', 0]
    if cr:
        w['21'] = {'class_type': 'ImageScale', 'inputs': {'image': ['9', 0], 'upscale_method': 'lanczos', 'width': cw, 'height': ch, 'crop': 'disabled'}}
        out = ['21', 0]
    dest = ['4', 0]
    if cnt > 1:
        w['22'] = {'class_type': 'RepeatImageBatch', 'inputs': {'image': ['4', 0], 'amount': cnt}}
        dest = ['22', 0]
    w['10'] = {'class_type': 'ImageCompositeMasked', 'inputs': {'destination': dest, 'source': out, 'x': cx if cr else 0, 'y': cy if cr else 0, 'resize_source': False, 'mask': ['25', 0]}}
    w['11'] = {'class_type': 'SaveImage', 'inputs': {'filename_prefix': 'JM/edit', 'images': ['10', 0]}}
    return w


def wf_upscale(s, image):
    c = custom_wf('upscale', {'%IMAGE%': image})
    if c:
        return c
    w = {'1': {'class_type': 'LoadImage', 'inputs': {'image': image}}}
    ups = comfy_list('UpscaleModelLoader', 'model_name') or []
    model = s['upscaler'] if s['upscaler'] in ups else (ups[0] if ups else '')
    if model:
        w['2'] = {'class_type': 'UpscaleModelLoader', 'inputs': {'model_name': model}}
        w['3'] = {'class_type': 'ImageUpscaleWithModel', 'inputs': {'upscale_model': ['2', 0], 'image': ['1', 0]}}
    else:
        w['3'] = {'class_type': 'ImageScaleBy', 'inputs': {'image': ['1', 0], 'upscale_method': 'lanczos', 'scale_by': 2.0}}
    w['4'] = {'class_type': 'SaveImage', 'inputs': {'filename_prefix': 'JM/up', 'images': ['3', 0]}}
    return w


def comfy_run(job, wf):
    try:
        r = http_json(comfy('/prompt'), {'prompt': wf, 'client_id': 'jm-studio'}, timeout=30)
    except urllib.error.HTTPError as e:
        detail = e.read().decode('utf-8', 'replace')[:600]
        raise RuntimeError('ComfyUI가 작업을 거절했습니다: ' + detail)
    pid = r.get('prompt_id')
    if not pid:
        raise RuntimeError('ComfyUI가 작업을 받지 않았습니다: ' + json.dumps(r, ensure_ascii=False)[:600])
    t0 = time.time()
    while time.time() - t0 < 1800:
        if job.get('cancel'):
            raise RuntimeError('취소했습니다')
        time.sleep(1.0)
        h = http_json(comfy('/history/' + pid), timeout=15).get(pid)
        job['msg'] = 'ComfyUI에서 만드는 중… %d초' % int(time.time() - t0)
        if not h:
            continue
        st = h.get('status') or {}
        if st.get('status_str') == 'error':
            raise RuntimeError('ComfyUI에서 오류가 났습니다. ComfyUI 창의 오류 내용을 확인해 주세요.')
        outs = []
        for node in (h.get('outputs') or {}).values():
            for im in node.get('images') or []:
                if im.get('type', 'output') == 'output':
                    outs.append(im)
        if outs or st.get('completed'):
            files = []
            for im in outs:
                q = urllib.parse.urlencode({'filename': im['filename'], 'subfolder': im.get('subfolder', ''), 'type': im.get('type', 'output')})
                files.append(store_image(http(comfy('/view?' + q), timeout=120)))
            if not files:
                raise RuntimeError('ComfyUI가 끝났지만 결과 이미지가 없습니다.')
            return files
    raise RuntimeError('30분이 지나도 끝나지 않아 멈췄습니다.')


def run_job(jid, p):
    job = JOBS[jid]
    try:
        s = settings()
        kind = p.get('type')
        if kind == 'gen':
            if not str(p.get('prompt', '')).strip():
                raise RuntimeError('프롬프트가 비어 있습니다.')
            p['count'] = max(1, min(8, int(p.get('count', 1))))
            p['width'] = max(256, min(2048, int(p.get('width', 1024)) // 8 * 8))
            p['height'] = max(256, min(2048, int(p.get('height', 1024)) // 8 * 8))
            files = comfy_run(job, wf_gen(s, p))
        elif kind == 'edit':
            f = p.get('file', '')
            if not FILE_RE.match(f) or not os.path.exists(os.path.join(IMG, f)):
                raise RuntimeError('원본 이미지를 찾지 못했습니다.')
            mask = base64.b64decode(p.get('mask', ''))
            if sniff(mask) != 'png':
                raise RuntimeError('수정할 영역 정보가 올바르지 않습니다.')
            job['msg'] = 'ComfyUI로 이미지 보내는 중…'
            with open(os.path.join(IMG, f), 'rb') as fh:
                img = comfy_upload('jm_' + f, fh.read())
            msk = comfy_upload('jm_mask_' + uuid.uuid4().hex[:8] + '.png', mask)
            files = comfy_run(job, wf_edit(s, p, img, msk))
        elif kind == 'upscale':
            f = p.get('file', '')
            if not FILE_RE.match(f) or not os.path.exists(os.path.join(IMG, f)):
                raise RuntimeError('원본 이미지를 찾지 못했습니다.')
            with open(os.path.join(IMG, f), 'rb') as fh:
                img = comfy_upload('jm_' + f, fh.read())
            files = comfy_run(job, wf_upscale(s, img))
        else:
            raise RuntimeError('알 수 없는 작업입니다.')
        job.update(status='done', files=files, msg='완료')
    except urllib.error.URLError:
        job.update(status='error', msg='ComfyUI에 연결하지 못했습니다. ComfyUI가 켜져 있는지, 설정의 주소가 맞는지 확인해 주세요.')
    except Exception as e:
        job.update(status='error', msg=str(e))


# ---------------- 검수 AI ----------------
def vision(prompt, images, role=None):
    s = settings()
    if s['vision_provider'] == 'anthropic':
        if not s['anthropic_key']:
            raise RuntimeError('설정에 API 키가 없습니다.')
        content = [{'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/jpeg', 'data': b}} for b in images]
        content.append({'type': 'text', 'text': prompt})
        try:
            r = http_json('https://api.anthropic.com/v1/messages', {'model': s['anthropic_model'], 'max_tokens': 2000, 'messages': [{'role': 'user', 'content': content}]},
                          {'x-api-key': s['anthropic_key'], 'anthropic-version': '2023-06-01'}, 180)
        except urllib.error.HTTPError as e:
            raise RuntimeError('검수 AI(API)가 거절했습니다 (%d): %s' % (e.code, e.read().decode('utf-8', 'replace')[:300]))
        return ''.join(b.get('text', '') for b in r.get('content', []) if b.get('type') == 'text')
    model = s['ollama_model']
    if role == 'text' and not images and s.get('text_model'):
        model = s['text_model']  # 글만 읽고 판단하는 단계는 글 모델로 (2단계 검수)
    if not model:
        raise RuntimeError('설정에서 검수에 쓸 모델을 골라 주세요.')
    msg = {'role': 'user', 'content': prompt}
    if images:
        msg['images'] = images
    try:
        r = http_json(s['ollama_url'].rstrip('/') + '/api/chat', {'model': model, 'stream': False, 'format': 'json', 'messages': [msg], 'options': {'temperature': 0}}, timeout=600)
    except urllib.error.HTTPError as e:
        raise RuntimeError('Ollama가 거절했습니다 (%d): %s' % (e.code, e.read().decode('utf-8', 'replace')[:300]))
    except urllib.error.URLError:
        raise RuntimeError('Ollama에 연결하지 못했습니다. Ollama가 켜져 있는지 확인해 주세요.')
    return (r.get('message') or {}).get('content', '')


def chat(system, messages):
    s = settings()
    msgs = [{'role': m.get('role'), 'content': str(m.get('content', ''))[:20000]} for m in messages if isinstance(m, dict) and m.get('role') in ('user', 'assistant')][-24:]
    while msgs and msgs[0]['role'] != 'user':
        msgs.pop(0)
    if not msgs:
        raise RuntimeError('보낼 말이 없습니다.')
    if s['vision_provider'] == 'anthropic':
        if not s['anthropic_key']:
            raise RuntimeError('설정에 API 키가 없습니다.')
        try:
            r = http_json('https://api.anthropic.com/v1/messages', {'model': s['anthropic_model'], 'max_tokens': 4000, 'system': system, 'messages': msgs},
                          {'x-api-key': s['anthropic_key'], 'anthropic-version': '2023-06-01'}, 180)
        except urllib.error.HTTPError as e:
            raise RuntimeError('대화 AI(API)가 거절했습니다 (%d): %s' % (e.code, e.read().decode('utf-8', 'replace')[:300]))
        return ''.join(b.get('text', '') for b in r.get('content', []) if b.get('type') == 'text')
    model = s['ollama_model']
    if not model:
        raise RuntimeError('설정에서 AI 모델을 골라 주세요.')
    try:
        r = http_json(s['ollama_url'].rstrip('/') + '/api/chat', {'model': model, 'stream': False, 'format': 'json', 'messages': [{'role': 'system', 'content': system}] + msgs, 'options': {'temperature': 0.4}}, timeout=600)
    except urllib.error.HTTPError as e:
        raise RuntimeError('Ollama가 거절했습니다 (%d): %s' % (e.code, e.read().decode('utf-8', 'replace')[:300]))
    except urllib.error.URLError:
        raise RuntimeError('Ollama에 연결하지 못했습니다. Ollama가 켜져 있는지 확인해 주세요.')
    return (r.get('message') or {}).get('content', '')


def health():
    s = settings()
    ck = comfy_list('CheckpointLoaderSimple', 'ckpt_name')
    up = comfy_list('UpscaleModelLoader', 'model_name') if ck is not None else None
    try:
        tags = http_json(s['ollama_url'].rstrip('/') + '/api/tags', timeout=3)
        models = [m.get('name') for m in tags.get('models', []) if m.get('name')]
        ol = True
    except Exception:
        models, ol = [], False
    return {'comfy': {'ok': ck is not None, 'checkpoints': ck or [], 'upscalers': up or []}, 'ollama': {'ok': ol, 'models': models},
            'custom': {k: os.path.exists(os.path.join(WF, k + '.json')) for k in ('gen', 'edit', 'upscale')}, 'settings': public_settings()}


# ---------------- HTTP ----------------
class H(BaseHTTPRequestHandler):
    server_version = 'JMStudio/1'

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype='application/json; charset=utf-8', cache=False):
        if not isinstance(body, (bytes, bytearray)):
            body = json.dumps(body, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'public, max-age=31536000, immutable' if cache else 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def ok_origin(self):
        host = (self.headers.get('Host') or '').split(':')[0]
        if host not in ('127.0.0.1', 'localhost'):
            return False
        if self.command != 'GET' and self.headers.get('X-JM') != '1':
            return False
        return True

    def body(self, limit=80 * 1024 * 1024):
        n = int(self.headers.get('Content-Length') or 0)
        if n > limit:
            raise ValueError('파일이 너무 큽니다 (80MB까지)')
        return self.rfile.read(n) if n else b''

    def do_GET(self):
        if not self.ok_origin():
            return self.send(403, {'error': '이 PC에서만 접속할 수 있습니다'})
        path = urllib.parse.urlparse(self.path).path
        try:
            if path in ('/', '/index.html'):
                with open(os.path.join(ROOT, 'index.html'), 'rb') as f:
                    return self.send(200, f.read(), 'text/html; charset=utf-8')
            if path.startswith('/img/'):
                name = path[5:]
                fp = os.path.join(IMG, name)
                if not FILE_RE.match(name) or not os.path.exists(fp):
                    return self.send(404, {'error': '없는 이미지'})
                ext = name.rsplit('.', 1)[1]
                with open(fp, 'rb') as f:
                    return self.send(200, f.read(), CTYPE[ext], cache=True)
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if path == '/api/state':
                d = load_proj(ppath((qs.get('p') or [''])[0]))
                if d is None:
                    return self.send(404, {'error': '프로젝트를 찾지 못했습니다'})
                return self.send(200, {'state': d.get('state'), 'name': d.get('name', ''), 'rev': d.get('rev', 0), 'recovered': bool(d.get('recovered'))})
            if path == '/api/projects':
                res = []
                for pid, d in all_projects():
                    ims = node_imgs(d)
                    res.append({'id': pid, 'name': d.get('name', ''), 'updated': d.get('updated', 0), 'count': len(ims),
                                'graded': len([n for n in ims if n.get('res')]), 'thumbs': [n['asset'] for n in ims[:4]]})
                return self.send(200, {'projects': res})
            if path == '/api/library':
                used = {}
                for pid, d in all_projects():
                    for n in node_imgs(d):
                        used.setdefault(n['asset'], []).append({'id': pid, 'name': d.get('name', ''), 'label': n.get('name', '')})
                ims = []
                for fn in os.listdir(IMG):
                    if FILE_RE.match(fn) and fn.rsplit('.', 1)[1] not in VIDEO_EXT:
                        stt = os.stat(os.path.join(IMG, fn))
                        ims.append({'file': fn, 'mtime': int(stt.st_mtime * 1000), 'size': stt.st_size, 'used': used.get(fn, [])})
                ims.sort(key=lambda x: -x['mtime'])
                return self.send(200, {'images': ims[:600], 'total': len(ims)})
            if path == '/api/overview':
                res = []
                for pid, d in all_projects():
                    res.append({'id': pid, 'name': d.get('name', ''), 'graded': [{'name': n.get('name', ''), 'asset': n['asset'], 'src': n.get('src', ''), 'res': n['res']} for n in node_imgs(d) if isinstance(n.get('res'), list)]})
                return self.send(200, {'projects': res})
            if path == '/api/health':
                return self.send(200, health())
            if path == '/api/kv':
                k = (qs.get('k') or [''])[0]
                if not re.match(r'^[a-z]{2,20}$', k):
                    return self.send(400, {'error': '잘못된 요청'})
                return self.send(200, {'value': load_json(os.path.join(DATA, 'kv_' + k + '.json'), None)})
            if path.startswith('/api/job/'):
                j = JOBS.get(path[9:])
                if not j:
                    return self.send(404, {'error': '없는 작업'})
                return self.send(200, {k: j.get(k) for k in ('status', 'msg', 'files')})
            return self.send(404, {'error': '없는 주소'})
        except Exception as e:
            return self.send(500, {'error': str(e)})

    def do_PUT(self):
        return self.do_POST()

    def do_POST(self):
        if not self.ok_origin():
            return self.send(403, {'error': '허용되지 않은 요청입니다'})
        u = urllib.parse.urlparse(self.path)
        path = u.path
        try:
            raw = self.body()
            if path == '/api/upload':
                return self.send(200, {'file': store_image(raw)})
            data = json.loads(raw.decode('utf-8')) if raw else {}
            if path == '/api/state':
                if not isinstance(data, dict) or not isinstance(data.get('nodes'), list):
                    return self.send(400, {'error': '저장할 내용이 올바르지 않습니다'})
                pid = (urllib.parse.parse_qs(u.query).get('p') or [''])[0]
                base = (urllib.parse.parse_qs(u.query).get('rev') or [None])[0]
                with LOCK:
                    d = load_proj(ppath(pid))
                    if d is None:
                        return self.send(404, {'error': '프로젝트를 찾지 못했습니다'})
                    cur = int(d.get('rev', 0))
                    if base is not None and base.isdigit() and int(base) != cur:
                        return self.send(409, {'error': 'conflict', 'rev': cur})
                    d.pop('recovered', None)
                    d['state'] = data
                    d['rev'] = cur + 1
                    d['updated'] = int(time.time() * 1000)
                    save_json(ppath(pid), d)
                return self.send(200, {'ok': True, 'rev': cur + 1})
            if path == '/api/projects':
                return self.send(200, {'id': new_project(data.get('name') or '새 프로젝트', data.get('state') if isinstance(data.get('state'), dict) else None)})
            if path == '/api/project/rename':
                with LOCK:
                    d = load_proj(ppath(data.get('id')))
                    if d is None:
                        return self.send(404, {'error': '프로젝트를 찾지 못했습니다'})
                    d['name'] = str(data.get('name') or '')[:80] or d.get('name', '')
                    save_json(ppath(data.get('id')), d)
                return self.send(200, {'ok': True})
            if path == '/api/project/delete':
                src = ppath(data.get('id'))
                if os.path.exists(src):
                    os.replace(src, os.path.join(TRASH, 'project_%s_%d.json' % (data.get('id'), int(time.time()))))
                return self.send(200, {'ok': True})
            if path == '/api/update':
                # 저장소(git)로 받은 경우에만: 최신 파일을 내려받고, 서버 파일이 바뀌었으면 스스로 다시 켠다. 명령은 고정이고 바깥 입력을 쓰지 않는다.
                import subprocess
                repo = os.path.dirname(ROOT)
                if not os.path.isdir(os.path.join(repo, '.git')):
                    return self.send(400, {'error': '이 폴더는 저장소로 받은 것이 아니라 자동으로 최신 버전을 받을 수 없습니다.'})
                me = os.path.abspath(__file__)
                before = os.path.getmtime(me)
                try:
                    r = subprocess.run(['git', '-C', repo, 'pull', '--ff-only'], capture_output=True, text=True, timeout=90)
                except Exception as e:
                    return self.send(500, {'error': '최신 버전을 받지 못했습니다: %s' % e})
                out = (r.stdout + r.stderr).strip()[-600:]
                if r.returncode != 0:
                    return self.send(500, {'error': '최신 버전을 받지 못했습니다: ' + out})
                restart = os.path.getmtime(me) != before
                if restart:
                    def again():
                        os.environ['JM_NO_BROWSER'] = '1'
                        os.execv(sys.executable, [sys.executable, me] + sys.argv[1:])
                    threading.Timer(0.8, again).start()
                return self.send(200, {'ok': True, 'restart': restart, 'out': out})
            if path == '/api/quit':
                threading.Timer(0.3, lambda: os._exit(0)).start()
                return self.send(200, {'ok': True})
            if path == '/api/kv':
                k = (urllib.parse.parse_qs(u.query).get('k') or [''])[0]
                if not re.match(r'^[a-z]{2,20}$', k):
                    return self.send(400, {'error': '잘못된 요청'})
                with LOCK:
                    save_json(os.path.join(DATA, 'kv_' + k + '.json'), data.get('value'))
                return self.send(200, {'ok': True})
            if path == '/api/delete':
                moved = 0
                keep = sample_files()
                for pid, d in all_projects():
                    if pid != data.get('p'):
                        keep.update(n['asset'] for n in node_imgs(d))
                for name in data.get('files', []):
                    if isinstance(name, str) and FILE_RE.match(name) and name not in keep and os.path.exists(os.path.join(IMG, name)):
                        os.replace(os.path.join(IMG, name), os.path.join(TRASH, name))
                        moved += 1
                return self.send(200, {'moved': moved})
            if path == '/api/settings':
                cur = load_json(SETTINGS, {})
                for k, v in data.items():
                    if k not in DEFAULTS:
                        continue
                    if k == 'anthropic_key':
                        if isinstance(v, str) and v.strip():
                            cur[k] = v.strip()
                        continue
                    if isinstance(DEFAULTS[k], (int, float)) and not isinstance(DEFAULTS[k], bool):
                        v = float(v)
                        v = int(v) if isinstance(DEFAULTS[k], int) else v
                    else:
                        v = str(v).strip()
                    cur[k] = v
                if data.get('clear_key'):
                    cur.pop('anthropic_key', None)
                with LOCK:
                    save_json(SETTINGS, cur)
                return self.send(200, health())
            if path == '/api/chat':
                return self.send(200, {'text': chat(str(data.get('system', ''))[:20000], data.get('messages') if isinstance(data.get('messages'), list) else [])})
            if path == '/api/vision':
                imgs = [b for b in data.get('images', []) if isinstance(b, str)][:6]
                return self.send(200, {'text': vision(str(data.get('prompt', '')), imgs, data.get('role'))})
            if path == '/api/job':
                jid = uuid.uuid4().hex[:12]
                JOBS[jid] = {'status': 'run', 'msg': '시작하는 중…', 'files': []}
                threading.Thread(target=run_job, args=(jid, data), daemon=True).start()
                return self.send(200, {'job': jid})
            if path.startswith('/api/cancel/'):
                j = JOBS.get(path[12:])
                if j:
                    j['cancel'] = True
                return self.send(200, {'ok': True})
            return self.send(404, {'error': '없는 주소'})
        except Exception as e:
            return self.send(500, {'error': str(e)})


def main():
    migrate()
    srv = None
    for attempt in range(2):
        try:
            srv = ThreadingHTTPServer(('127.0.0.1', PORT), H)
            break
        except OSError:
            if attempt == 0:
                print('이전에 켜 둔 프로그램을 끄고 새로 켭니다…')
                try:
                    http('http://127.0.0.1:%d/api/quit' % PORT, b'{}', {'X-JM': '1', 'Content-Type': 'application/json'}, 3)
                except Exception:
                    pass
                time.sleep(1.5)
    if srv is None:
        print('%d번 포트를 다른 프로그램이 쓰고 있습니다. 이전에 연 검은 창이 있으면 닫고 다시 실행해 주세요.' % PORT)
        webbrowser.open('http://127.0.0.1:%d/' % PORT)
        time.sleep(6)
        return
    url = 'http://127.0.0.1:%d/' % PORT
    print('JM 스튜디오가 켜졌습니다:', url)
    print('이 창을 닫으면 프로그램이 꺼집니다.')
    if not os.environ.get('JM_NO_BROWSER'):
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
