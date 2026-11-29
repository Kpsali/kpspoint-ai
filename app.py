import io
import os
import google.generativeai as genai
from gtts import gTTS  # Text to Speech-ന് വേണ്ടി
from PIL import Image
import qrcode
import replicate
import streamlit as st
from supabase import Client, create_client

# --- Page Configuration ---
st.set_page_config(
    page_title="KPSPOINT AI Studio", page_icon="🚀", layout="centered"
)

# Custom CSS for Mobile Responsive & Fixed Chat Input Style
st.markdown(
    """
    <style>
        .stApp {
            background-color: #0e1117;
            color: #ffffff;
        }
        header[data-testid="stHeader"] {
            background: transparent !important;
        }
        @media screen and (max-width: 768px) {
            .stChatInput {
                position: fixed !important;
                bottom: 10px !important;
                left: 10px !important;
                right: 10px !important;
                padding: 0px !important;
                background-color: #0e1117 !important;
                z-index: 999999 !important;
            }
            .main .block-container {
                padding-bottom: 110px;
            }
        }
    </style>
""",
    unsafe_allow_html=True,
)

# --- API Configuration (Using st.secrets securely) ---
try:
    genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
    # മികച്ച ഫലങ്ങൾക്കായി gemini-1.5-flash അല്ലെങ്കിൽ gemini-2.5-flash ഉപയോഗിക്കുക
    model = genai.GenerativeModel("gemini-3.5-flash-lite")

    os.environ["REPLICATE_API_TOKEN"] = st.secrets["REPLICATE_API_TOKEN"]

    # --- Supabase Configuration ---
    url: str = st.secrets["SUPABASE_URL"]
    key: str = st.secrets["SUPABASE_KEY"]
    supabase: Client = create_client(url, key)
except Exception as e:
    st.error(
        f"⚠️ Please configure your Streamlit Secrets properly. Error: {e}"
    )
    st.stop()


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


# --- மொழி கண்டறியும் (Language detector helper for TTS) ---
def get_tts_language(text):
    # ലളിതമായ രീതിയിൽ മലയാളം അക്ഷരങ്ങൾ ഉണ്ടോ എന്ന് നോക്കുന്നു
    malayalam_chars = "അആഇഈഉഊഋഎഏഐഒഓഔകഖഗഘങചഛജഝഞടഠഡഢണതഥദധനപഫബഭമയരലവശഷസഹളഴറ"
    if any(char in text for char in malayalam_chars):
        return "ml"
    return "en"  # ഡിഫോൾട്ട് ഇംഗ്ലീഷ്


# --- Sidebar UI ---
with st.sidebar:
    st.image(
        "https://kpspoint.com/cdn/shop/files/kpspoint.kpkpkp.png?v=1785303809&width=500",
        width=200,
    )
    st.title("KPSPOINT AI")
    st.markdown("---")

    st.subheader("🔐 Login / Sign Up")
    user_email = st.text_input("Enter your email to start:")

    if user_email:
        credits = get_user_credits(user_email)
        st.success(f"Logged in: {user_email}")
        st.metric("💰 Your Credits", credits)

        st.markdown("---")
        st.subheader("💳 Recharge Credits")
        st.write("**Price:** ₹100 = 10 Credits")

        st.markdown("#### 📱 UPI Scan & Pay")
        qr_buffer = generate_upi_qr()
        st.image(qr_buffer, width=180)
        st.code("shoukathali.kalathingalpalliyali@federal", language=None)

        st.markdown("---")
        st.markdown("#### 🌍 International Users")
        st.link_button("Pay via PayPal 💵", "https://paypal.me/kpyard")

        st.markdown("---")
        st.write("📸 **After payment**, send screenshot to:")
        st.write("**WhatsApp:** +91 88487 03120")
        st.write("⚡ Added within 5 minutes!")

# --- Main App UI ---
if not user_email:
    st.markdown(
        "<h1 style='text-align: center; color: #4F8BF9;'>🚀 Welcome to KPSPOINT AI Studio</h1>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<h3 style='text-align: center; color: gray;'>Please enter your email in the sidebar to start.</h3>",
        unsafe_allow_html=True,
    )
    st.stop()

credits = get_user_credits(user_email)
if credits <= 0:
    st.error(
        "❌ You have 0 credits left! Please recharge from the sidebar to continue."
    )
    st.stop()

# --- Mode Selection ---
ai_mode = st.radio(
    "Choose Service:",
    [
        "💬 AI Chat & File Analyzer",
        "🎨 Image Generator (1 Credit)",
        "🎥 Video Generator (5 Credits)",
    ],
    horizontal=True,
)

st.markdown("---")

# ==================== 1. AI CHAT & FILE ANALYZER ====================
if ai_mode == "💬 AI Chat & File Analyzer":
    st.title("🤖 AI Assistant")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Display Chat History with Audio Replay Option
    for idx, message in enumerate(st.session_state.messages):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            if message["role"] == "assistant":
                try:
                    lang = get_tts_language(message["content"])
                    tts = gTTS(text=message["content"], lang=lang)
                    audio_bytes = io.BytesIO()
                    tts.write_to_fp(audio_bytes)
                    audio_bytes.seek(0)
                    st.audio(audio_bytes, format="audio/mp3")
                except Exception:
                    pass

    # Extra Features Toolbar
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        uploaded_file = st.file_uploader(
            "Upload Image/File",
            type=["png", "jpg", "jpeg", "pdf", "txt"],
            label_visibility="collapsed",
        )
    with col2:
        use_camera = st.toggle("📷 Camera", value=False)
    with col3:
        audio_input = st.audio_input("🎙️ Voice")

    camera_photo = None
    if use_camera:
        camera_photo = st.camera_input("Capture photo")

    active_file = uploaded_file if uploaded_file else camera_photo
    prompt = st.chat_input("Ask AI anything...")

    # വോയ്സ് ഇൻപുട്ട് വന്നിട്ടുണ്ടെങ്കിൽ അതിനെ ജെമിനിക്ക് മനസ്സിലാകുന്ന രീതിയിലേക്ക് മാറ്റുന്നു
    if audio_input and not prompt:
        prompt = (
            "Please listen to this voice message and reply appropriately in the"
            " same language (if Malayalam, reply in Malayalam)."
        )
        active_file = audio_input

    if prompt or active_file:
        file_to_send = None
        input_text = prompt if prompt else "Analyze this voice note."

        # ഫയൽ ഹാൻഡ്‌ലിംഗ് (ഓഡിയോ അല്ലെങ്കിൽ ഇമേജ്)
        if active_file:
            try:
                if hasattr(active_file, "type") and "audio" in active_file.type:
                    # GenAI SDK-ലേക്ക് ഓഡിയോ ബൈറ്റ്‌സ് അയക്കാൻ genai.upload_file ഉപയോഗിക്കാം അല്ലെങ്കിൽ inline ഡാറ്റ
                    bytes_data = active_file.read()
                    # ജെമിനിക്ക് വേണ്ടി ടെംപററി ഫയൽ ആയി സേവ് ചെയ്ത് അപ്ലോഡ് ചെയ്യാം
                    temp_audio_path = "temp_audio.wav"
                    with open(temp_audio_path, "wb") as f:
                        f.write(bytes_data)
                    file_to_send = genai.upload_file(temp_audio_path)
                elif isinstance(active_file, Image.Image):
                    file_to_send = active_file
                else:
                    file_to_send = Image.open(active_file)
            except Exception as e:
                st.error(f"File processing error: {e}")

        st.session_state.messages.append(
            {"role": "user", "content": input_text}
        )
        with st.chat_message("user"):
            st.markdown(input_text)
            if active_file and not hasattr(active_file, "type"):
                try:
                    st.image(active_file, width=200)
                except Exception:
                    pass

        with st.chat_message("assistant"):
            with st.spinner("⏳ AI is thinking..."):
                try:
                    gemini_history = [
                        {"role": m["role"], "parts": [m["content"]]}
                        for m in st.session_state.messages[:-1]
                    ]

                    chat_session = model.start_chat(history=gemini_history)

                    if file_to_send:
                        # ഓഡിയോയോ ഫോട്ടോയോ ഒപ്പം ടെക്സ്റ്റും അയക്കുന്നു
                        response = chat_session.send_message(
                            [file_to_send, input_text]
                        )
                    else:
                        response = chat_session.send_message(input_text)

                    st.markdown(response.text)

                    # ഏത് ഭാഷയാണെന്ന് കണ്ടുപിടിച്ച് (ഉദാഹരണത്തിന് മലയാളം) അതേ ശൈലിയിൽ സൗണ്ട് പ്ലേ ചെയ്യുന്നു
                    try:
                        lang = get_tts_language(response.text)
                        tts = gTTS(text=response.text, lang=lang)
                        audio_bytes = io.BytesIO()
                        tts.write_to_fp(audio_bytes)
                        audio_bytes.seek(0)
                        st.audio(audio_bytes, format="audio/mp3")
                    except Exception as tts_err:
                        print(f"TTS Error: {tts_err}")

                    st.session_state.messages.append(
                        {"role": "assistant", "content": response.text}
                    )
                except Exception as e:
                    st.error(f"Error: {e}")

# ==================== 2. IMAGE GENERATOR ====================
elif ai_mode == "🎨 Image Generator (1 Credit)":
    st.title("🎨 AI Image Generator")
    st.write("Generate stunning images using Replicate (Costs 1 Credit)")

    img_prompt = st.text_input(
        "Enter image prompt:",
        placeholder="e.g., Futuristic cyberpunk city, 8k resolution",
    )

    if st.button("Generate Image 🖼️"):
        if not img_prompt.strip():
            st.warning("Please enter a prompt!")
        elif credits < 1:
            st.error("❌ Not enough credits!")
        else:
            with st.spinner("⏳ Generating image (takes 10-20 seconds)..."):
                try:
                    output = replicate.run(
                        "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
                        input={"prompt": img_prompt.strip()},
                    )
                    img_bytes = get_image_bytes(output)
                    st.image(img_bytes, caption="Generated Image")
                    deduct_credits(user_email, 1)
                    st.success("✅ Image generated & 1 credit deducted!")
                except Exception as e:
                    st.error(f"Error: {e}")

# ==================== 3. VIDEO GENERATOR ====================
elif ai_mode == "🎥 Video Generator (5 Credits)":
    st.title("🎥 AI Video Generator")
    st.write("Generate short cinematic clips (Costs 5 Credits)")

    video_prompt = st.text_input(
        "Enter video prompt:",
        placeholder="e.g., Drone shot of a waterfall in a lush green forest",
    )

    if st.button("Generate Video 🎬"):
        if not video_prompt.strip():
            st.warning("Please enter a prompt!")
        elif credits < 5:
            st.error("❌ You need at least 5 credits to generate a video.")
        else:
            with st.spinner("⏳ Generating video... This may take 1-2 minutes."):
                try:
                    output = replicate.run(
                        "anotherjesse/zeroscope-v2-xl:9f747673945c62801b13b84701c783929c0ee784e4748ec062204894dda1a351",
                        input={"prompt": video_prompt.strip()},
                    )
                    video_bytes = get_image_bytes(output)
                    st.success("✅ Video generated successfully!")
                    st.video(video_bytes)
                    deduct_credits(user_email, 5)
                except Exception as e:
                    st.error(f"Error: {e}")
