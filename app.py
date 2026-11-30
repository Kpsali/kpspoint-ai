import streamlit as st
import replicate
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

# --- Supabase Configuration ---
url: str = st.secrets["SUPABASE_URL"]
key: str = st.secrets["SUPABASE_KEY"]  # നിങ്ങളുടെ secrets-ൽ ഉള്ള കീയുടെ പേര് ഇവിടെ നൽകുക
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
    system_instruction=SYSTEM_INSTRUCTION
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

def get_image_bytes(output):
    item = (
        output[0]
        if isinstance(output, (list, tuple)) and len(output) > 0
        else output
    )
    if hasattr(item, "read"):
        return item.read()
    return item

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

    if "chat_session" not in st.session_state:
        st.session_state.chat_session = model.start_chat(history=[])

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    with st.container():
        col1, col2 = st.columns([2, 2])
        with col1:
            uploaded_file = st.file_uploader(
                "Upload Image/File",
                type=["png", "jpg", "jpeg", "pdf", "txt"],
                label_visibility="collapsed",
            )
        with col2:
            use_camera = st.toggle("📷 Use Camera", value=False)

        camera_photo = None
        if use_camera:
            camera_photo = st.camera_input("Capture photo")

    prompt = st.chat_input("Ask AI anything...")
    active_file = uploaded_file if uploaded_file else camera_photo

    if prompt or active_file:
        file_to_send = None
        input_text = prompt if prompt else "Analyze this attachment."

        if active_file:
            if isinstance(active_file, Image.Image):
                file_to_send = active_file
            else:
                try:
                    file_to_send = Image.open(active_file)
                except Exception:
                    file_to_send = active_file

        st.session_state.messages.append({"role": "user", "content": input_text})
        with st.chat_message("user"):
            st.markdown(input_text)
            if active_file:
                try:
                    st.image(active_file, width=200)
                except Exception:
                    st.write(f"📎 Attached File: {getattr(active_file, 'name', 'File')}")

        with st.chat_message("assistant"):
            with st.spinner("⏳ AI is thinking..."):
                try:
                    if file_to_send:
                        response = model.generate_content([file_to_send, input_text])
                    else:
                        response = st.session_state.chat_session.send_message(input_text)

                    st.markdown(response.text)
                    st.session_state.messages.append({"role": "assistant", "content": response.text})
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

# ==================== 3. VIDEO GENERATOR (5 Credits) ====================
elif ai_mode == "🎥 Video Generator (5 Credits)":
    st.title("🎥 AI Video Generator")
    st.write("Generate cinematic high-definition video clips (Costs 5 Credits)")

    video_prompt = st.text_input(
        "Enter video prompt:",
        placeholder="e.g., Cinematic drone shot flying through a neon-lit futuristic city",
    )

    # ഉപയോക്താവിന് നിങ്ങൾ ചോദിച്ച സൈസുകൾ തിരഞ്ഞെടുക്കാൻ സെലക്റ്റ് ബോക്സ് നൽകുന്നു
    size_option = st.selectbox(
        "Select Video Resolution & Aspect Ratio:",
        (
            "Reels / TikTok (1080 x 1920)",
            "Instagram Post (1080 x 1080)",
            "Portrait Post (1080 x 1350)",
            "YouTube Landscape (1920 x 1080)",
            "Standard (576 x 320) - Default"
        )
    )

    # ഉപയോക്താവ് തിരഞ്ഞെടുക്കുന്ന ഓപ്ഷന് അനുസരിച്ച് Width ഉം Height ഉം സെറ്റ് ചെയ്യുന്നു
    if "1080 x 1920" in size_option:
        width, height = 576, 1024  # Zeroscope താങ്ങുന്ന അനുപാതം (Vertical)
    elif "1080 x 1080" in size_option:
        width, height = 512, 512   # Square
    elif "1080 x 1350" in size_option:
        width, height = 512, 640   # Portrait 4:5 ratio
    elif "1920 x 1080" in size_option:
        width, height = 1024, 576  # Landscape HD
    else:
        width, height = 576, 320   # Default

    if st.button("Generate Video 🎬"):
        if not video_prompt.strip():
            st.warning("Please enter a prompt!")
        elif credits < 5:
            st.error("❌ You need at least 5 credits to generate a video.")
        else:
            with st.spinner("⏳ Generating video... Please wait..."):
                try:
                    output = replicate.run(
                        "anotherjesse/zeroscope-v2-xl:9f747673945c62801b13b84701c783929c0ee784e4748ec062204894dda1a351",
                        input={
                            "prompt": video_prompt.strip(),
                            "fps": 24,          
                            "num_frames": 24,   
                            "width": width,     
                            "height": height    
                        },
                    )

                    video_bytes = get_image_bytes(output)
                    st.success("✅ Video generated successfully!")
                    st.video(video_bytes)
                    deduct_credits(user_email, 5)
                except Exception as e:
                    st.error(f"Error: {e}")
