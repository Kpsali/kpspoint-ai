import io
import os
import google.generativeai as genai
from PIL import Image
import qrcode
import replicate
import streamlit as st
from supabase import Client, create_client

# --- App Page Config ---
st.set_page_config(
    page_title="kpspoint AI Studio", page_icon="🚀", layout="wide"
)

# --- ZOOM & MOBILE OPTIMIZED CSS ---
zoom_level = st.sidebar.session_state.get("zoom_level", 100)

st.markdown(
    f"""
    <style>
        .stApp {{
            background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
            color: #f8fafc;
            zoom: {zoom_level}%;
        }}
        [data-testid="stSidebar"] {{
            background-color: #090d16;
            border-right: 1px solid #1e293b;
        }}
        /* Fixed Bottom Chat Input */
        .stChatInput {{
            position: fixed !important;
            bottom: 60px !important;
            left: 50% !important;
            transform: translateX(-50%) !important;
            width: 90% !important;
            max-width: 800px !important;
            z-index: 999999 !important;
        }
        footer {{ visibility: hidden; }}
        .main .block-container {{
            padding-bottom: 160px !important;
        }}
        .stButton button {{
            background: linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%);
            color: white;
            border-radius: 10px;
            padding: 8px 16px;
            font-weight: bold;
            border: none;
        }}
    </style>
""",
    unsafe_allow_html=True,
)

# --- API Configuration ---
genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
model = genai.GenerativeModel("gemini-3.5-flash-lite")
os.environ["REPLICATE_API_TOKEN"] = st.secrets["REPLICATE_API_TOKEN"]

# --- Supabase Configuration ---
url: str = st.secrets["SUPABASE_URL"]
key: str = st.secrets["SUPABASE_KEY"]
supabase: Client = create_client(url, key)


# --- Helper Functions ---
def generate_upi_qr():
    upi_id = "shoukathali.kalathingalpalliyali@federal"
    payee_name = "KPSPOINT"
    amount = "100"
    note = "10 Credits"
    upi_link = f"upi://pay?pa={upi_id}&pn={payee_name}&am={amount}&cu=INR&tn={note}"

    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(upi_link)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def get_user_credits(email):
    try:
        response = (
            supabase.table("users").select("credits").eq("email", email).execute()
        )
        if response.data:
            return response.data[0]["credits"]
        else:
            supabase.table("users").insert(
                {"email": email, "credits": 10}
            ).execute()
            return 10
    except Exception as e:
        return 0


def deduct_credits(email, amount):
    current_credits = get_user_credits(email)
    new_credits = current_credits - amount
    supabase.table("users").update({"credits": new_credits}).eq(
        "email", email
    ).execute()
    return new_credits


def get_image_bytes(output):
    item = (
        output[0]
        if isinstance(output, (list, tuple)) and len(output) > 0
        else output
    )
    if hasattr(item, "read"):
        return item.read()
    return item


# ==================== SIDEBAR ====================
st.sidebar.title("🔐 KPSPOINT AI")
logo_url = "https://kpspoint.com/cdn/shop/files/kpspoint.kpkpkp.png?v=1785303809&width=500"
st.sidebar.image(logo_url, width=120, caption="KPSPOINT Studio")

user_email = st.sidebar.text_input("Enter your email to start:")

if user_email:
    credits = get_user_credits(user_email)
    st.sidebar.success(f"Logged in: {user_email}")
    st.sidebar.metric("💰 Your Credits", credits)

    # --- NAVIGATION MENU (Replaces Top Tabs for better Mobile UI) ---
    st.sidebar.markdown("---")
    app_mode = st.sidebar.radio(
        "📂 Navigation",
        ["💬 AI Chat & Tools", "🎨 Image Generator", "🎥 Video Generator", "⚙️ Settings & Upgrade"]
    )

    # Low Credit Block
    if credits <= 0 and app_mode != "⚙️ Settings & Upgrade":
        st.sidebar.error("❌ No credits left! Please upgrade.")
        app_mode = "⚙️ Settings & Upgrade"

    # ==================== TAB 1: CHAT WITH TOOLS ====================
    if app_mode == "💬 AI Chat & Tools":
        st.markdown("### 🤖 Advanced AI Assistant & Studio")

        if "messages" not in st.session_state:
            st.session_state.messages = []
        if "gemini_raw_history" not in st.session_state:
            st.session_state.gemini_raw_history = []
        if "library" not in st.session_state:
            st.session_state.library = []

        chat = model.start_chat(history=st.session_state.gemini_raw_history)

        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if "image" in message and message["image"]:
                    st.image(message["image"], width=300)

        with st.expander("➕ Bottom Toolkit (Image/File Upload, Camera, Voice, Web Search & Library)", expanded=False):
            col1, col2 = st.columns(2)
            with col1:
                uploaded_image = st.file_uploader("🖼️ Upload Image", type=["jpg", "jpeg", "png"])
                uploaded_file = st.file_uploader("📁 Upload File", type=["pdf", "txt", "docx"])
                enable_cam = st.checkbox("📸 Enable Camera Permission")
                camera_image = None
                if enable_cam:
                    camera_image = st.camera_input("Take a photo")
            with col2:
                web_search_enabled = st.checkbox("🌐 Enable Web Search")
                if st.button("⭐ Add Last Answer to Library"):
                    if st.session_state.messages:
                        last_msg = st.session_state.messages[-1]["content"]
                        st.session_state.library.append(last_msg)
                        st.success("Saved to Library! 📚")
                    else:
                        st.warning("No message to save.")
                audio_data = st.audio_input("🎙️ Voice Input (Record)")

        active_file = None
        display_img = None

        if uploaded_image:
            active_file = Image.open(uploaded_image)
            display_img = active_file
        elif camera_image:
            active_file = Image.open(camera_image)
            display_img = active_file
        elif uploaded_file:
            active_file = uploaded_file.read()
        elif audio_data:
            active_file = audio_data.read()

        prompt = st.chat_input("Type your message here...")

        if prompt or active_file or audio_data:
            user_text = prompt if prompt else "Analyze this attachment."
            if audio_data:
                user_text = "[Voice Input Audio Attached] " + user_text
            if web_search_enabled:
                user_text = f"[Web Search Active] {user_text}"

            st.session_state.messages.append(
                {"role": "user", "content": user_text, "image": display_img}
            )

            with st.chat_message("user"):
                st.markdown(user_text)
                if display_img:
                    st.image(display_img, width=300)
                if audio_data:
                    st.audio(audio_data)

            with st.chat_message("assistant"):
                with st.spinner("✨ AI is thinking..."):
                    try:
                        if active_file and not audio_data:
                            response = chat.send_message([active_file, user_text])
                        elif audio_data:
                            response = chat.send_message([{"mime_type": "audio/wav", "data": active_file}, user_text])
                        else:
                            response = chat.send_message(user_text)

                        st.markdown(response.text)
                        st.session_state.messages.append(
                            {"role": "model", "content": response.text}
                        )
                        st.session_state.gemini_raw_history = chat.history
                    except Exception as e:
                        st.error(f"Error: {e}")

        if st.session_state.library:
            with st.sidebar.expander("📚 Saved Library"):
                for idx, item in enumerate(st.session_state.library):
                    st.write(f"{idx+1}. {item[:40]}...")

    # ==================== TAB 2: IMAGE GENERATOR ====================
    elif app_mode == "🎨 Image Generator":
        st.markdown("### 🎨 AI Image Studio")
        img_prompt = st.text_input("Enter image prompt (English):", key="img_prt")
        if st.button("Generate Image 🖼️", key="btn_img"):
            if img_prompt and credits >= 1:
                with st.spinner("Generating image..."):
                    output = replicate.run(
                        "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
                        input={"prompt": img_prompt},
                    )
                    st.session_state["generated_img"] = get_image_bytes(output)
                    deduct_credits(user_email, 1)
                    st.rerun()

        if st.session_state.get("generated_img"):
            st.image(st.session_state["generated_img"], use_container_width=True)

    # ==================== TAB 3: VIDEO GENERATOR ====================
    elif app_mode == "🎥 Video Generator":
        st.markdown("### 🎥 AI Video Studio")
        video_prompt = st.text_input("Enter video prompt (English):", key="vid_prt")
        if st.button("Generate Video 🎬", key="btn_vid"):
            if video_prompt and credits >= 5:
                with st.spinner("Generating video... (Takes 1-2 mins)"):
                    output = replicate.run(
                        "anotherjesse/zeroscope-v2-xl:9f747673945c62801b13b84701c783929c0ee784e4748ec062204894dda1a351",
                        input={"prompt": video_prompt},
                    )
                    st.video(get_image_bytes(output))
                    deduct_credits(user_email, 5)

    # ==================== TAB 4: SETTINGS & UPGRADE (UPI QR & Zoom) ====================
    elif app_mode == "⚙️ Settings & Upgrade":
        st.markdown("### ⚙️ Settings & Credit Upgrade")

        st.subheader("🔍 Page Zoom Settings")
        zoom_level = st.slider("Adjust Page Zoom (%)", 75, 150, 100, 5)
        st.session_state["zoom_level"] = zoom_level
        if st.button("Apply Zoom"):
            st.rerun()

        st.markdown("---")
        st.subheader("🚀 Upgrade Credits (Scan & Pay)")
        st.write("Scan the UPI QR code below to add credits to your account:")

        col1, col2 = st.columns(2)
        with col1:
            st.image(generate_upi_qr(), width=200, caption="Scan with any UPI App")
        with col2:
            st.info("UPI ID for Payment:")
            st.code("shoukathali.kalathingalpalliyali@federal", language=None)
            st.success("After payment, contact admin or automated verification will update your credits.")

        st.markdown("---")
        st.subheader("📢 App Updates")
        st.info("Current Version: v1.2.0 (Stable)\n- Added Voice, Camera, File Uploads\n- Fixed Mobile Chat Input UI\n- Added Zoom & UPI Upgrade System")

else:
    st.info("👈 Please enter your email in the sidebar to start.")
