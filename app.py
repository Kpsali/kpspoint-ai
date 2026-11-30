import streamlit as st
import replicate
import fal_client
import io
import os
import google.generativeai as genai
from PIL import Image
import qrcode
from supabase import Client, create_client

# --- Page Configuration & Styling ---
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
        .card {
            background: #1e212b;
            padding: 20px;
            border-radius: 10px;
            border: 1px solid #30363d;
            margin-bottom: 20px;
        }
        @media screen and (max-width: 768px) {
            .stChatInput {
                position: fixed !important;
                bottom: 10px !important;
                left: 10px !important;
                right: 120px !important;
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

# --- API Configuration ---
genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
os.environ["REPLICATE_API_TOKEN"] = st.secrets["REPLICATE_API_TOKEN"]
if "FAL_API_KEY" in st.secrets:
    os.environ["FAL_KEY"] = st.secrets["FAL_API_KEY"]

# --- Supabase Configuration ---
url: str = st.secrets["SUPABASE_URL"]
key: str = st.secrets["SUPABASE_KEY"]
supabase: Client = create_client(url, key)

# --- SYSTEM INSTRUCTION FOR PURE MALAYALAM ---
SYSTEM_INSTRUCTION = """
You are a highly intelligent, fast, and multi-lingual AI assistant for KPSPOINT AI Studio.
CORE RULES:
1. Detect the user's input language. If the user types or speaks in Manglish, Romanized script, or Malayalam, you MUST reply back in **PURE MALAYALAM SCRIPT (മലയാളം ലിപിയിൽ മാത്രം)**.
2. If the user speaks in English, reply in English. Match their language context smoothly.
3. Keep answers precise, fast, context-aware, and helpful. Maintain conversation memory.
"""

model = genai.GenerativeModel(
    model_name="gemini-3.5-flash-lite",
    system_instruction=SYSTEM_INSTRUCTION,
)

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
            supabase.table("subscriptions")
            .select("credits")
            .eq("email", email)
            .execute()
        )
        if response.data:
            return response.data[0]["credits"]
        else:
            supabase.table("subscriptions").insert(
                {"email": email, "credits": 10}
            ).execute()
            return 10
    except Exception as e:
        st.error(f"Database Error: {e}")
        return 0

def deduct_credits(email, amount):
    current_credits = get_user_credits(email)
    new_credits = current_credits - amount
    supabase.table("subscriptions").update({"credits": new_credits}).eq(
        "email", email
    ).execute()
    return new_credits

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
        "💬 AI Chat & Voice",
        "🎨 Fal.ai Text-to-Image (1 Credit)",
        "🎥 Fal.ai Text-to-Video (5 Credits)",
        "🖼️ Fal.ai Image-to-Video (5 Credits)",
    ],
    horizontal=True,
)

st.markdown("---")

# ==================== 1. AI CHAT & VOICE ====================
if ai_mode == "💬 AI Chat & Voice":
    st.title("🤖 AI Assistant & Voice Chat")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    if "chat_session" not in st.session_state:
        st.session_state.chat_session = model.start_chat(history=[])

    if "last_audio_id" not in st.session_state:
        st.session_state.last_audio_id = None

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Voice Input Feature using Streamlit Audio Input
    st.markdown("### 🎙️ Voice Input")
    audio_value = st.audio_input("Record your voice prompt:")
    prompt = st.chat_input("Ask AI anything...")

    new_audio = False
    if audio_value is not None:
        current_audio_id = getattr(audio_value, "file_id", None) or len(
            audio_value.getvalue()
        )
        if current_audio_id != st.session_state.last_audio_id:
            st.session_state.last_audio_id = current_audio_id
            new_audio = True

    if new_audio:
        st.session_state.messages.append({"role": "user", "content": "🎙️ [Voice Input]"})
        with st.chat_message("user"):
            st.audio(audio_value)

        with st.chat_message("assistant"):
            with st.spinner("⏳ AI is thinking..."):
                try:
                    audio_bytes = audio_value.getvalue()
                    mime_type = getattr(audio_value, "type", None) or "audio/wav"
                    response = model.generate_content([
                        {"mime_type": mime_type, "data": audio_bytes},
                        "Listen to this audio query and answer accordingly in Pure Malayalam script.",
                    ])
                    st.markdown(response.text)
                    st.session_state.messages.append(
                        {"role": "assistant", "content": response.text}
                    )
                except Exception as e:
                    st.error(f"Error: {e}")

    elif prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("⏳ AI is thinking..."):
                try:
                    response = st.session_state.chat_session.send_message(prompt)
                    st.markdown(response.text)
                    st.session_state.messages.append(
                        {"role": "assistant", "content": response.text}
                    )
                except Exception as e:
                    st.error(f"Error: {e}")

# ==================== 2. FAL.AI TEXT-TO-IMAGE ====================
elif ai_mode == "🎨 Fal.ai Text-to-Image (1 Credit)":
    st.title("🎨 Fal.ai Text-to-Image Generator")
    st.write("Generate high-quality images using Fal.ai Flux")

    img_prompt = st.text_input(
        "Enter image prompt:", placeholder="e.g., Cyberpunk futuristic city"
    )

    aspect_ratio = st.selectbox(
        "Select Image Size / Aspect Ratio:",
        ("Square (1:1)", "Landscape (16:9)", "Portrait (9:16)"),
    )

    if st.button("Generate Image 🖼️", key="btn_gen_img"):
        if not img_prompt.strip():
            st.warning("Please enter a prompt!")
        elif credits < 1:
            st.error("❌ Not enough credits!")
        else:
            with st.spinner("⏳ Generating image..."):
                try:
                    arguments = {"prompt": img_prompt.strip()}
                    if "16:9" in aspect_ratio:
                        arguments["image_size"] = "landscape_16_9"
                    elif "9:16" in aspect_ratio:
                        arguments["image_size"] = "portrait_16_9"
                    else:
                        arguments["image_size"] = "square_hd"

                    handler = fal_client.submit(
                        "fal-ai/flux/schnell", arguments=arguments
                    )
                    result = handler.get()
                    image_url = result["images"][0]["url"]

                    st.image(image_url, caption="Generated Image")
                    deduct_credits(user_email, 1)
                    st.success("✅ Image generated & 1 credit deducted!")
                except Exception as e:
                    st.error(f"Error: {e}")

# ==================== 3. FAL.AI TEXT-TO-VIDEO ====================
elif ai_mode == "🎥 Fal.ai Text-to-Video (5 Credits)":
    st.title("🎥 Fal.ai Text-to-Video Generator")
    st.write("Generate cinematic videos from text using Fal.ai")

    video_prompt = st.text_input(
        "Enter video prompt:", placeholder="e.g., Drone shot over mountains, 4k"
    )

    v_resolution = st.selectbox(
        "Select Video Resolution / Size:",
        ("Landscape (1280x720)", "Portrait (720x1280)"),
    )

    if st.button("Generate Video 🎬", key="btn_t2v"):
        if not video_prompt.strip():
            st.warning("Please enter a prompt!")
        elif credits < 5:
            st.error("❌ You need at least 5 credits!")
        else:
            with st.spinner("⏳ Generating video (This may take a minute)..."):
                try:
                    arguments = {"prompt": video_prompt.strip()}
                    if "720x1280" in v_resolution:
                        arguments["width"] = 720
                        arguments["height"] = 1280
                    else:
                        arguments["width"] = 1280
                        arguments["height"] = 720

                    handler = fal_client.submit(
                        "fal-ai/ltx-video", arguments=arguments
                    )
                    result = handler.get()
                    video_url = result["video"]["url"]

                    st.video(video_url)
                    deduct_credits(user_email, 5)
                    st.success("✅ Video generated & 5 credits deducted!")
                except Exception as e:
                    st.error(f"Error: {e}")

# ==================== 4. FAL.AI IMAGE-TO-VIDEO ====================
elif ai_mode == "🖼️ Fal.ai Image-to-Video (5 Credits)":
    st.title("🖼️ Fal.ai Image-to-Video Generator")
    st.write("Animate your uploaded image using Fal.ai")

    i2v_prompt = st.text_input(
        "Enter animation prompt (Optional):",
        placeholder="e.g., Make water flow and wind blow",
    )
    uploaded_i2v = st.file_uploader(
        "Upload Image to Animate:", type=["jpg", "jpeg", "png"]
    )

    if uploaded_i2v is not None:
        st.image(uploaded_i2v, caption="Source Image", width=300)

    if st.button("Animate Image 🚀", key="btn_i2v"):
        if uploaded_i2v is None:
            st.warning("Please upload an image first!")
        elif credits < 5:
            st.error("❌ You need at least 5 credits!")
        else:
            with st.spinner("⏳ Animating image... Please wait..."):
                try:
                    image_url = fal_client.upload(uploaded_i2v)

                    handler = fal_client.submit(
                        "fal-ai/stable-video-diffusion",
                        arguments={
                            "prompt": i2v_prompt.strip()
                            if i2v_prompt
                            else "high quality animation",
                            "image_url": image_url,
                        },
                    )
                    result = handler.get()
                    output_video_url = result["video"]["url"]

                    st.video(output_video_url)
                    deduct_credits(user_email, 5)
                    st.success("✅ Video generated & 5 credits deducted!")
                except Exception as e:
                    st.error(f"Error: {e}")
