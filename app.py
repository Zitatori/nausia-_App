# app.py
# つわりスワイプ 🍓 - 画像メイン / 画像アイコン丸ボタン / 即切替 / ⭐ギャラリー / Like数表示
# 依存: streamlit, pillow
import streamlit as st
from PIL import Image
import sqlite3, os, io, uuid
from datetime import datetime
from pathlib import Path
import base64  # ← 追加

BASE_DIR = Path(__file__).parent.resolve()
ASSETS = BASE_DIR / "assets"   # ← heart.png / cross.png / star_on.png / star_off.png をここに

HEART    = ASSETS / "heart.png"
CROSS    = ASSETS / "cross.png"
STAR_ON  = ASSETS / "star_on.png"
STAR_OFF = ASSETS / "star_off.png"

def b64(path: Path) -> str:
    try:
        return base64.b64encode(path.read_bytes()).decode("utf-8")
    except Exception:
        return ""

heart_b64   = b64(HEART)
cross_b64   = b64(CROSS)
star_on_b64 = b64(STAR_ON)
star_off_b64= b64(STAR_OFF)

def b64(path: str) -> str:
    try:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    except Exception:
        return ""  # 見つからない時は空

heart_b64   = b64(HEART)
cross_b64   = b64(CROSS)
star_on_b64 = b64(STAR_ON)
star_off_b64= b64(STAR_OFF)


# ----------------- 基本設定 -----------------
st.set_page_config(page_title="つわりスワイプ", page_icon="🍓", layout="centered")

ASSETS = "assets"  # アイコン画像フォルダ
HEART = os.path.join(ASSETS, "heart.png")
CROSS = os.path.join(ASSETS, "cross.png")
STAR_ON = os.path.join(ASSETS, "star_on.png")
STAR_OFF = os.path.join(ASSETS, "star_off.png")

st.markdown(
    f"""
    <style>
      /* 共通 */
      .btn-like .stButton>button,
      .btn-pass .stButton>button,
      .btn-star .stButton>button {{
        width:72px !important; height:72px !important; border-radius:999px !important;
        background-size:56% auto !important; background-position:center !important; background-repeat:no-repeat !important;
        border:2px solid rgba(255,153,200,0.45) !important;
        box-shadow:0 8px 16px rgba(255,153,200,0.25) !important;
        color:transparent !important; font-size:0 !important; padding:0 !important;
      }}

      /* 各ボタンの背景（画像が無ければ none になるだけ。他ボタンには影響なし） */
      .btn-like .stButton>button {{
        background-image:url("data:image/png;base64,{heart_b64}") !important;
      }}
      .btn-pass .stButton>button {{
        background-image:url("data:image/png;base64,{cross_b64}") !important;
      }}
      .btn-star.on .stButton>button {{
        background-image:url("data:image/png;base64,{star_on_b64}") !important;
      }}
      .btn-star.off .stButton>button {{
        background-image:url("data:image/png;base64,{star_off_b64}") !important;
      }}

      /* フォールバック（画像なしでも“丸ボタン＋絵文字”で見える） */
      .btn-like .stButton>button[style*="background-image: none"]::after {{ content:"❤"; font-size:28px; color:#ff6699; }}
      .btn-pass .stButton>button[style*="background-image: none"]::after {{ content:"✕"; font-size:28px; color:#aa6677; }}
      .btn-star.on  .stButton>button[style*="background-image: none"]::after {{ content:"★"; font-size:28px; color:#ccaa44; }}
      .btn-star.off .stButton>button[style*="background-image: none"]::after {{ content:"☆"; font-size:28px; color:#ccaa44; }}
      .btn-like .stButton>button[style*="background-image: none"],
      .btn-pass .stButton>button[style*="background-image: none"],
      .btn-star .stButton>button[style*="background-image: none"] {{
        position:relative; display:grid; place-items:center;
      }}
    </style>
    """,
    unsafe_allow_html=True,
)


st.markdown('<div class="h1">つわりスワイプ 🍓</div>', unsafe_allow_html=True)
st.markdown('<div class="caption">画像を見て「❤️ / ❌」、気に入ったら「⭐」であとから見返せる</div>', unsafe_allow_html=True)
st.write("")

# ----------------- ユーザー識別（匿名） -----------------
if "user_id" not in st.session_state:
    st.session_state["user_id"] = str(uuid.uuid4())
USER_ID = st.session_state["user_id"]

# ----------------- ストレージ（SQLite + /uploads） -----------------
DB_PATH = "data.db"
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL;")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS images (
          id TEXT PRIMARY KEY,
          path TEXT NOT NULL,
          caption TEXT,
          uploader TEXT,
          like_count INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS votes (
          image_id TEXT NOT NULL,
          user_id TEXT NOT NULL,
          value INTEGER NOT NULL CHECK (value IN (1,-1)),
          created_at TEXT NOT NULL,
          PRIMARY KEY (image_id, user_id),
          FOREIGN KEY (image_id) REFERENCES images(id) ON DELETE CASCADE
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS favorites (
          image_id TEXT NOT NULL,
          user_id TEXT NOT NULL,
          created_at TEXT NOT NULL,
          PRIMARY KEY (image_id, user_id),
          FOREIGN KEY (image_id) REFERENCES images(id) ON DELETE CASCADE
        );
    """)
    conn.commit(); conn.close()

init_db()

# ----------------- DB操作 -----------------
def add_image(file_bytes: bytes, caption: str, uploader: str) -> None:
    img_id = str(uuid.uuid4())
    filename = f"{img_id}.jpg"
    path = os.path.join(UPLOAD_DIR, filename)
    with open(path, "wb") as f:
        f.write(file_bytes)
    conn = get_conn()
    conn.execute(
        "INSERT INTO images (id, path, caption, uploader, like_count, created_at) VALUES (?,?,?,?,?,?)",
        (img_id, path, caption, uploader, 0, datetime.utcnow().isoformat()),
    )
    conn.commit(); conn.close()

def get_next_for_user(user_id: str):
    """未投票の画像を like_count DESC, created_at DESC で1枚"""
    conn = get_conn(); cur = conn.cursor()
    cur.execute("""
        SELECT id, path, caption, like_count FROM images
        WHERE id NOT IN (SELECT image_id FROM votes WHERE user_id = ?)
        ORDER BY like_count DESC, datetime(created_at) DESC
        LIMIT 1
    """, (user_id,))
    row = cur.fetchone()
    conn.close()
    return row

def get_vote(image_id: str, user_id: str):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT value FROM votes WHERE image_id=? AND user_id=?", (image_id, user_id))
    row = cur.fetchone(); conn.close()
    return (row["value"] if row else None)

def set_vote(image_id: str, user_id: str, value: int):
    """投票保存 + like_count調整。ボタンクリック直後に次へ切替（明示 rerun 不要）。"""
    prev = get_vote(image_id, user_id)
    delta = 0
    if prev is None:
        delta = 1 if value == 1 else 0
    else:
        if prev == 1 and value == -1: delta = -1
        elif prev == -1 and value == 1: delta = +1
    conn = get_conn(); cur = conn.cursor()
    cur.execute(
        "INSERT INTO votes (image_id, user_id, value, created_at) VALUES (?,?,?,?) "
        "ON CONFLICT(image_id, user_id) DO UPDATE SET value=excluded.value, created_at=excluded.created_at",
        (image_id, user_id, value, datetime.utcnow().isoformat()),
    )
    if delta != 0:
        cur.execute("UPDATE images SET like_count = like_count + ? WHERE id = ?", (delta, image_id))
    conn.commit(); conn.close()

def is_favorited(image_id: str, user_id: str) -> bool:
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT 1 FROM favorites WHERE image_id=? AND user_id=?", (image_id, user_id))
    ok = cur.fetchone() is not None
    conn.close(); return ok

def toggle_favorite(image_id: str, user_id: str):
    conn = get_conn(); cur = conn.cursor()
    if is_favorited(image_id, user_id):
        cur.execute("DELETE FROM favorites WHERE image_id=? AND user_id=?", (image_id, user_id))
    else:
        cur.execute(
            "INSERT OR IGNORE INTO favorites (image_id, user_id, created_at) VALUES (?,?,?)",
            (image_id, user_id, datetime.utcnow().isoformat()),
        )
    conn.commit(); conn.close()

def get_favorites(user_id: str):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("""
        SELECT i.id, i.path, i.caption, i.like_count
        FROM favorites f JOIN images i ON i.id = f.image_id
        WHERE f.user_id = ?
        ORDER BY datetime(f.created_at) DESC
    """, (user_id,))
    rows = cur.fetchall(); conn.close()
    return rows

# ----------------- 画像ユーティリティ -----------------
def compress_to_jpeg(raw: bytes, max_side: int = 1080, quality: int = 85) -> bytes:
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = img.size
    scale = min(max_side / max(w, h), 1.0)
    if scale < 1.0:
        img = img.resize((int(w*scale), int(h*scale)))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()

# ----------------- 画面構成 -----------------
tab_feed, tab_upload, tab_fav = st.tabs(["🍽 フィード", "📤 投稿する", "⭐ お気に入り"])

# ---- フィード ----
with tab_feed:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown('<div class="h2">Likeが多い順で1枚ずつ</div>', unsafe_allow_html=True)

    item = get_next_for_user(USER_ID)
    if not item:
        st.info("今は表示できる画像がないみたい。\n右タブ「投稿する」から1枚あげてみてね！")
    else:
        img_id, path, caption, like_count = item["id"], item["path"], item["caption"] or "", item["like_count"]

        st.markdown('<div class="imgbox">', unsafe_allow_html=True)
        st.image(path, use_column_width=True)
        st.markdown('</div>', unsafe_allow_html=True)

        # Like数
        st.markdown(f'<span class="chip">❤️ {like_count}</span>', unsafe_allow_html=True)
        if caption: st.caption(caption)

        # アイコン丸ボタン 3 つ（❤️ / ❌ / ⭐）
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown('<div class="btn-like">', unsafe_allow_html=True)
            if st.button("like", key=f"like-{img_id}", use_container_width=True):
                set_vote(img_id, USER_ID, 1)
                st.rerun()  # 即切替

        with c2:
            st.markdown('<div class="btn-pass">', unsafe_allow_html=True)
            if st.button("pass", key=f"pass-{img_id}", use_container_width=True):
                set_vote(img_id, USER_ID, -1)
                st.rerun()

        with c3:
            fav_now = is_favorited(img_id, USER_ID)
            star_state_class = "on" if fav_now else "off"
            st.markdown(f'<div class="btn-star {star_state_class}">', unsafe_allow_html=True)
            if st.button("star", key=f"fav-{img_id}", use_container_width=True):
                toggle_favorite(img_id, USER_ID)
                st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

# ---- 投稿（送信後にリフレッシュ）----
with tab_upload:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown('<div class="h2">画像を投稿（ひとことは任意）</div>', unsafe_allow_html=True)

    # ← 重要：キーを付ける
    up = st.file_uploader(
        "写真を選択",
        type=["png","jpg","jpeg","webp"],
        accept_multiple_files=False,
        key="upload_file",                # ★
    )
    cap = st.text_input(
        "ひとこと（任意）",
        placeholder="例: いちごクリーム、冷たくてさっぱり",
        key="caption_text",               # ★
    )

    # プレビュー（任意）
    if up is not None:
        raw = up.read()
        small = compress_to_jpeg(raw, max_side=1080, quality=85)
        st.image(io.BytesIO(small), use_column_width=True, caption="プレビュー")

    if st.button("📤 投稿する", type="primary", use_container_width=True):
        if st.session_state.get("upload_file") is None:
            st.warning("画像を選んでね")
        else:
            try:
                # up は read() 済みなので session_state から再取得は不要
                add_image(small if up.type != "image/png" else small, cap, uploader=USER_ID[:8])
                st.success("アップロード完了！")

                # ★★★ リセットここだけ ★★★
                st.session_state["upload_file"] = None     # file_uploader をクリア
                st.session_state["caption_text"] = ""      # テキストをクリア
                st.rerun()                                 # 画面をリフレッシュ
            except Exception as e:
                st.error(f"アップロード失敗: {e}")

    st.markdown('</div>', unsafe_allow_html=True)


# ---- お気に入り（⭐）ギャラリー ----
with tab_fav:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown('<div class="h2">あなたの⭐ギャラリー</div>', unsafe_allow_html=True)

    favs = get_favorites(USER_ID)
    if not favs:
        st.info("まだ⭐がありません。フィードで⭐を押すとここに溜まります。")
    else:
        for r in favs:
            st.markdown('<div class="imgbox">', unsafe_allow_html=True)
            st.image(r["path"], use_column_width=True)
            st.markdown('</div>', unsafe_allow_html=True)
            if r["caption"]:
                st.caption(r["caption"])
            st.markdown(f'<span class="chip">❤️ {r["like_count"]}</span>', unsafe_allow_html=True)
            st.write("")

    st.markdown('</div>', unsafe_allow_html=True)

st.caption("※ 無料デプロイだとサーバ再起動でデータが消えることがあります。本番は外部ストレージ導入推奨。")
