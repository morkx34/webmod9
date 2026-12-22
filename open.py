import io
import os
import random
import re
from collections import OrderedDict
from datetime import timedelta
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import LinearSegmentedColormap, to_rgba
import numpy as np
from flask import Flask, render_template, request, send_file, session, jsonify, make_response
from werkzeug.security import check_password_hash, generate_password_hash

import db

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'webmod9-dev-secret-change-me')
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

db.init_db()

MIME = {
    'png': 'image/png',
    'jpeg': 'image/jpeg',
    'jpg': 'image/jpeg',
    'svg': 'image/svg+xml',
    'pdf': 'application/pdf',
}

PREVIEW_DPI = 80
EXPORT_DPI = 120
PLOT_CACHE_MAX = 64
_plot_cache = OrderedDict()


def sanitize_filename(name, fallback='mod9_pattern'):
    if not name or not str(name).strip():
        return fallback
    s = str(name).strip()
    s = re.sub(r'[\\/:*?"<>|]', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    if not s:
        return fallback
    return s[:100]


def get_poly_points(s, x, y, cx, cy):
    if s == 0: return [(cx, cy), (x+1, cy), (x+1, y+1)]
    if s == 1: return [(cx, cy), (cx, y+1), (x+1, y+1)]
    if s == 2: return [(cx, cy), (x, y+1), (cx, y+1)]
    if s == 3: return [(cx, cy), (x, y+1), (x, cy)]
    if s == 4: return [(cx, cy), (x, cy), (x, y)]
    if s == 5: return [(cx, cy), (cx, y), (x, y)]
    if s == 6: return [(cx, cy), (x+1, y), (cx, y)]
    return [(cx, cy), (x+1, y), (x+1, cy)]


def mod9_color_count_addition(index):
    return ((index // 9) + (index % 9)) % 9


def mod9_color_count_multiplication(index):
    return ((index // 9) * (index % 9)) % 9


def create_pattern(grid_count, mode='multiplication', seed=42):
    rng = random.Random(seed)
    pattern_by_r = {0: ()}
    for r in range(1, 9):
        pattern_by_r[r] = tuple(rng.sample(range(8), r))
    data = {}
    for row in range(grid_count):
        for col in range(grid_count):
            index = row * grid_count + col
            r = mod9_color_count_multiplication(index) if mode == 'multiplication' else mod9_color_count_addition(index)
            data[(col, row)] = pattern_by_r[r]
    return data


def reflect(data, size, fx=False, fy=False):
    MAP_FX = {0:3, 3:0, 1:2, 2:1, 7:4, 4:7, 6:5, 5:6}
    MAP_FY = {0:7, 7:0, 1:6, 6:1, 2:5, 5:2, 3:4, 4:3}
    out = {}
    for (x, y), v in data.items():
        nx, ny = (size - 1 - x) if fx else x, (size - 1 - y) if fy else y
        nv = tuple((MAP_FX[s] if fx else s) for s in v)
        if fy: nv = tuple(MAP_FY[s] for s in nv)
        out[(nx, ny)] = nv
    return out


def _norm_hex(value, default='ffffff'):
    h = (value or default).replace('#', '').strip()
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    return '#' + h[:6]


def _parse_color_list(req, list_key, c1_key, c2_key, default_c1, default_c2):
    list_str = (req.args.get(list_key) or '').strip()
    if list_str:
        colors = [_norm_hex(c.strip()) for c in list_str.split(',') if c.strip()]
        if len(colors) >= 2:
            return colors
        if len(colors) == 1:
            colors.append(_norm_hex(req.args.get(c2_key), default_c2.lstrip('#')))
            return colors
    return [
        _norm_hex(req.args.get(c1_key), default_c1.lstrip('#')),
        _norm_hex(req.args.get(c2_key), default_c2.lstrip('#')),
    ]


def _make_colormap(name, colors):
    return LinearSegmentedColormap.from_list(name, colors)


def gradient_value(x, y, size, direction):
    if size <= 1:
        return 0.5
    if direction == 'horizontal':
        return x / (size - 1)
    if direction == 'vertical':
        return (size - 1 - y) / (size - 1)
    if direction == 'diagonal':
        return (x + y) / (size * 2 - 2)
    if direction == 'diagonal_up':
        return (x + (size - 1 - y)) / (size * 2 - 2)
    if direction == 'radial':
        dist = ((x - (size - 1) / 2) ** 2 + (y - (size - 1) / 2) ** 2) ** 0.5
        return min(dist / (size * 0.85), 1.0)
    return 0.5


def build_bg_grid(size, direction):
    res = max(size * 24, 96)
    if size <= 1:
        return np.full((res, res), 0.5)
    xs = np.linspace(0, size - 1, res)
    ys = np.linspace(0, size - 1, res)
    x, y = np.meshgrid(xs, ys)
    if direction == 'horizontal':
        return x / (size - 1)
    if direction == 'vertical':
        return (size - 1 - y) / (size - 1)
    if direction == 'diagonal':
        return (x + y) / (size * 2 - 2)
    if direction == 'diagonal_up':
        return (x + (size - 1 - y)) / (size * 2 - 2)
    if direction == 'radial':
        dist = np.sqrt((x - (size - 1) / 2) ** 2 + (y - (size - 1) / 2) ** 2)
        return np.minimum(dist / (size * 0.85), 1.0)
    return np.full((res, res), 0.5)


def parse_plot_params(req):
    bg_legacy = _norm_hex(req.args.get('bg'), 'ffffff')
    bg_type = req.args.get('bg_type', 'solid')
    opacity = max(0.0, min(1.0, req.args.get('opacity', 100, type=float) / 100.0))
    line_opacity = max(0.0, min(1.0, req.args.get('line_opacity', 50, type=float) / 100.0))
    bg_opacity = max(0.0, min(1.0, req.args.get('bg_opacity', 100, type=float) / 100.0))
    fill_colors = _parse_color_list(req, 'fill_colors', 'c1', 'c2', '#610019', '#ffcc00')
    bg_colors = _parse_color_list(req, 'bg_colors', 'bg_c1', 'bg_c2', bg_legacy, '#ffffff')
    return {
        'mode': req.args.get('mode', 'multiplication'),
        'fill_type': req.args.get('fill_type', 'solid'),
        'direction': req.args.get('dir', 'diagonal'),
        'seed': req.args.get('seed', random.getrandbits(64), type=int),
        'c1': fill_colors[0],
        'c2': fill_colors[-1],
        'fill_colors': fill_colors,
        'bg_type': bg_type,
        'bg_c1': bg_colors[0],
        'bg_c2': bg_colors[-1],
        'bg_colors': bg_colors,
        'bg_dir': req.args.get('bg_dir', 'diagonal'),
        'opacity': opacity,
        'line_opacity': line_opacity,
        'bg_opacity': bg_opacity,
    }


def render_pattern_figure(p):
    grid = 9
    base = create_pattern(grid, p['mode'], p['seed'])
    q1, q2 = base, reflect(base, grid, fx=True)
    q3, q4 = reflect(base, grid, fy=True), reflect(base, grid, fx=True, fy=True)

    full = {}
    for dx, dy, q in [(0, 0, q1), (grid, 0, q2), (0, grid, q3), (grid, grid, q4)]:
        for (x, y), v in q.items():
            full[(x + dx, y + dy)] = v

    size = grid * 2
    fig, ax = plt.subplots(figsize=(8, 8))
    face = p['bg_c1']
    fig.patch.set_facecolor('none')
    ax.set_facecolor('none')

    if p['bg_type'] == 'gradient':
        bg_grid = build_bg_grid(size, p['bg_dir'])
        bg_cmap = _make_colormap('bg', p['bg_colors'])
        ax.imshow(bg_grid, extent=[0, size, 0, size], origin='lower', cmap=bg_cmap,
                  aspect='equal', interpolation='bilinear', alpha=p['bg_opacity'], zorder=0)
    else:
        ax.add_patch(patches.Rectangle((0, 0), size, size, facecolor=p['bg_c1'], edgecolor='none',
                                       alpha=p['bg_opacity'], zorder=0))

    fill_cmap = _make_colormap('fill', p['fill_colors']) if p['fill_type'] == 'gradient' else None

    polys = []
    facecolors = []
    inner_lines = []
    outer_lines = []
    for x in range(size):
        for y in range(size):
            cx, cy = x + 0.5, y + 0.5
            if p['fill_type'] == 'solid':
                face_color = p['c1']
            else:
                face_color = fill_cmap(gradient_value(x, y, size, p['direction']))

            for s in full.get((x, y), []):
                polys.append(get_poly_points(s, x, y, cx, cy))
                facecolors.append(to_rgba(face_color, alpha=p['opacity']))

            inner_lines.extend([
                [(x, y), (x + 1, y + 1)],
                [(x, y + 1), (x + 1, y)],
                [(cx, y), (cx, y + 1)],
                [(x, cy), (x + 1, cy)],
            ])
            outer_lines.extend([
                [(x, y), (x + 1, y)],
                [(x + 1, y), (x + 1, y + 1)],
                [(x + 1, y + 1), (x, y + 1)],
                [(x, y + 1), (x, y)],
            ])

    if polys:
        ax.add_collection(PolyCollection(
            polys, facecolors=facecolors, edgecolors='none', zorder=1,
        ))
    ax.add_collection(LineCollection(
        inner_lines, colors='black', linewidths=0.5,
        alpha=p['line_opacity'] * 0.6, zorder=3,
    ))
    ax.add_collection(LineCollection(
        outer_lines, colors='black', linewidths=0.8,
        alpha=p['line_opacity'], zorder=4,
    ))

    ax.axvline(grid, lw=2, color='black', alpha=p['line_opacity'], zorder=5)
    ax.axhline(grid, lw=2, color='black', alpha=p['line_opacity'], zorder=5)
    ax.set_xlim(0, size)
    ax.set_ylim(0, size)
    ax.set_aspect('equal')
    ax.axis('off')
    return fig, face


def figure_to_buffer(fig, fmt, facecolor, dpi=None, bg_opacity=1.0):
    buf = io.BytesIO()
    transparent = bg_opacity < 1.0
    save_kw = dict(bbox_inches='tight', pad_inches=0)
    if dpi is not None:
        save_kw['dpi'] = dpi
    if fmt in ('jpeg', 'jpg'):
        save_kw['format'] = 'jpeg'
        save_kw['facecolor'] = 'white' if transparent else (facecolor or 'white')
        fig.savefig(buf, **save_kw)
    elif fmt == 'svg':
        save_kw['format'] = 'svg'
        save_kw['transparent'] = transparent
        if not transparent:
            save_kw['facecolor'] = facecolor
        fig.savefig(buf, **save_kw)
    elif fmt == 'pdf':
        save_kw['format'] = 'pdf'
        if transparent:
            save_kw['transparent'] = True
        else:
            save_kw['facecolor'] = facecolor
        fig.savefig(buf, **save_kw)
    else:
        save_kw['format'] = 'png'
        if transparent:
            save_kw['transparent'] = True
        else:
            save_kw['facecolor'] = facecolor
        fig.savefig(buf, **save_kw)
    plt.close(fig)
    buf.seek(0)
    return buf


def _plot_cache_key(p, fmt, dpi):
    items = []
    for k, v in sorted(p.items()):
        if isinstance(v, list):
            v = tuple(v)
        items.append((k, v))
    return (tuple(items), fmt, dpi)


def _get_cached_plot(p, fmt, dpi):
    key = _plot_cache_key(p, fmt, dpi)
    if key in _plot_cache:
        _plot_cache.move_to_end(key)
        return _plot_cache[key]
    fig, face = render_pattern_figure(p)
    data = figure_to_buffer(fig, fmt, face, dpi=dpi, bg_opacity=p['bg_opacity']).getvalue()
    _plot_cache[key] = data
    if len(_plot_cache) > PLOT_CACHE_MAX:
        _plot_cache.popitem(last=False)
    return data


def _png_response(data, max_age=300):
    resp = make_response(data)
    resp.headers['Content-Type'] = 'image/png'
    resp.headers['Cache-Control'] = f'private, max-age={max_age}'
    return resp


@app.route('/plot.png')
def plot_png():
    p = parse_plot_params(request)
    data = _get_cached_plot(p, 'png', PREVIEW_DPI)
    return _png_response(data)


@app.route('/export.<fmt>')
def export_plot(fmt):
    fmt = fmt.lower()
    if fmt not in MIME:
        return 'Unsupported format. Use png, jpeg, svg, or pdf.', 400
    p = parse_plot_params(request)
    ext = 'jpeg' if fmt == 'jpg' else fmt
    dpi = None if ext in ('svg', 'pdf') else EXPORT_DPI
    data = _get_cached_plot(p, ext, dpi)
    download_name = f"{sanitize_filename(request.args.get('name', ''))}.{fmt}"
    return send_file(io.BytesIO(data), mimetype=MIME[fmt],
                     as_attachment=True, download_name=download_name)


def _random_hex():
    return format(random.randint(0, 0xFFFFFF), '06x')


def _hero_params(**kwargs):
    fc = [_random_hex() for _ in range(3)]
    bc = [_random_hex() for _ in range(3)]
    params = dict(
        mode='multiplication', fill_type='gradient', dir='diagonal',
        seed=random.randint(0, 999999),
        c1=fc[0], c2=fc[-1], fill_colors=','.join(fc),
        bg_type='gradient', bg_c1=bc[0], bg_c2=bc[-1], bg_colors=','.join(bc),
        bg_dir='radial', bg_opacity=100, opacity=100, line_opacity=50,
    )
    params.update(kwargs)
    return params


def _params_query(params):
    return '&'.join(f'{k}={params[k]}' for k in params)


def _plot_query(params):
    return f'/plot.png?{_params_query(params)}'


def _design_url(params):
    return f'/design?{_params_query(params)}'


USERNAME_RE = re.compile(r'^[a-zA-Z0-9_]{3,20}$')


def _json_error(message, status=400):
    return jsonify({'error': message}), status


def _current_user():
    uid = session.get('user_id')
    if not uid:
        return None
    return db.get_user_by_id(uid)


def _require_login():
    user = _current_user()
    if not user:
        return None, _json_error('กรุณาเข้าสู่ระบบ', 401)
    return user, None


def _normalize_username(username):
    if not username or not str(username).strip():
        return None
    username = str(username).strip().lower()
    if not USERNAME_RE.match(username):
        return None
    return username


def _login_field(data):
    """Accept username, login, or email keys (legacy clients)."""
    for key in ('username', 'login', 'email'):
        value = data.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ''


def _find_user_for_login(raw_login):
    """Resolve account by username or legacy email."""
    if not raw_login:
        return None
    login = raw_login.strip().lower()
    if '@' in login:
        return db.get_user_by_email(login)
    username = _normalize_username(login)
    if username:
        user = db.get_user_by_username(username)
        if user:
            return user
    return db.get_user_by_email(login)


def _user_public(user, include_design_count=False):
    payload = {
        'id': user['id'],
        'username': user.get('username'),
        'created_at': user.get('created_at'),
    }
    if include_design_count:
        payload['design_count'] = db.count_designs(user['id'])
    return payload


@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json(silent=True) or {}
    username = _normalize_username(data.get('username'))
    password = data.get('password') or ''

    if not username:
        return _json_error('ชื่อผู้ใช้ต้องมี 3–20 ตัวอักษร (a-z, 0-9, _)')
    if len(password) < 6:
        return _json_error('รหัสผ่านต้องมีอย่างน้อย 6 ตัวอักษร')

    if db.get_user_by_username(username):
        return _json_error('ชื่อผู้ใช้นี้ถูกใช้งานแล้ว', 409)

    user_id = db.create_user(username, generate_password_hash(password))
    session.permanent = True
    session['user_id'] = user_id
    user = db.get_user_by_id(user_id)
    return jsonify({'user': _user_public(user)}), 201


@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json(silent=True) or {}
    raw_login = _login_field(data)
    password = data.get('password') or ''

    if not raw_login or not password:
        return _json_error('กรุณากรอกชื่อผู้ใช้และรหัสผ่าน')

    user = _find_user_for_login(raw_login)
    if not user or not check_password_hash(user['password_hash'], password):
        return _json_error('ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง', 401)

    session.permanent = True
    session['user_id'] = user['id']
    return jsonify({'user': _user_public(user)})


@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({'ok': True})


@app.route('/api/me')
def api_me():
    user = _current_user()
    if not user:
        return _json_error('กรุณาเข้าสู่ระบบ', 401)
    return jsonify({'user': _user_public(user, include_design_count=True)})


@app.route('/api/profile', methods=['PATCH'])
def api_update_profile():
    user, err = _require_login()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    username = _normalize_username(data.get('username'))
    if not username:
        return _json_error('ชื่อผู้ใช้ต้องมี 3–20 ตัวอักษร (a-z, 0-9, _)')

    existing = db.get_user_by_username(username)
    if existing and existing['id'] != user['id']:
        return _json_error('ชื่อผู้ใช้นี้ถูกใช้งานแล้ว', 409)

    db.update_username(user['id'], username)
    user = db.get_user_by_id(user['id'])
    return jsonify({'user': _user_public(user, include_design_count=True)})


@app.route('/api/change-password', methods=['POST'])
def api_change_password():
    user, err = _require_login()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    old_password = data.get('old_password') or ''
    new_password = data.get('new_password') or ''

    if not old_password or not new_password:
        return _json_error('กรุณากรอกรหัสผ่านเดิมและรหัสผ่านใหม่')
    if len(new_password) < 6:
        return _json_error('รหัสผ่านใหม่ต้องมีอย่างน้อย 6 ตัวอักษร')

    full_user = db.get_user_by_id(user['id'], include_hash=True)
    if not full_user or not check_password_hash(full_user['password_hash'], old_password):
        return _json_error('รหัสผ่านเดิมไม่ถูกต้อง', 401)

    db.update_password(user['id'], generate_password_hash(new_password))
    return jsonify({'ok': True})


@app.route('/api/designs', methods=['GET'])
def api_list_designs():
    user, err = _require_login()
    if err:
        return err
    return jsonify({'designs': db.list_designs(user['id'])})


@app.route('/api/designs', methods=['POST'])
def api_create_design():
    user, err = _require_login()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    title = (data.get('title') or '').strip()
    if not title:
        return _json_error('กรุณาระบุชื่อลาย')

    params = {k: v for k, v in data.items() if k not in ('title', 'id', 'created_at', 'createdAt')}
    design_id = db.create_design(user['id'], title[:100], params)
    return jsonify({'id': design_id}), 201


@app.route('/api/designs/<int:design_id>', methods=['PUT'])
def api_update_design(design_id):
    user, err = _require_login()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    title = (data.get('title') or '').strip()
    if not title:
        return _json_error('กรุณาระบุชื่อลาย')

    params = {k: v for k, v in data.items() if k not in ('title', 'id', 'created_at', 'createdAt')}
    if not db.update_design(user['id'], design_id, title[:100], params):
        return _json_error('ไม่พบลายนี้', 404)
    return jsonify({'id': design_id, 'ok': True})


@app.route('/api/designs/<int:design_id>', methods=['DELETE'])
def api_delete_design(design_id):
    user, err = _require_login()
    if err:
        return err
    if not db.delete_design(user['id'], design_id):
        return _json_error('ไม่พบลายนี้', 404)
    return jsonify({'ok': True})


@app.route('/')
def home():
    hero_params = _hero_params()
    return render_template(
        'home.html',
        hero_plot_url=_plot_query(hero_params),
        hero_design_url=_design_url(hero_params),
        hero_params=hero_params,
    )


@app.route('/design')
def design():
    return render_template('design.html')


@app.route('/profile')
def profile():
    return render_template('profile.html')

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
