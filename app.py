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
    page_title="KPSPOINT AI Studio | Premium", page_icon="💎", layout="centered"
)

# Custom CSS for Dark Premium UI, Mobile Responsiveness & Scroll Buttons
st.markdown(
    """
    <style>
        .stApp {
            background: linear-gradient(135deg, #090d16 0%, #151b2b 100%);
            color: #f8fafc;
        }
        header[data-testid="stHeader"] {
            background: transparent !important;
        }
        .main .block-container {
            padding-top: 2rem;
            padding-bottom: 120px;
        }
        .premium-card {
            background: rgba(30, 41, 59, 0.7);
            backdrop-filter: blur(10px);
            padding: 25px;
            border-radius: 16px;
            border: 1px solid rgba(255, 255, 255, 0.1);
            box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
            margin-bottom: 20px;
        }
        .stButton button {
            background: linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%);
            color: white;
            border-radius: 10px;
            font-weight: 600;
            border: none;
            padding: 0.6rem 1.2rem;
            box-shadow: 0 4px 12px rgba(59, 130, 246, 0.4);
            transition: all 0.3s ease;
        }
        .stButton button:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 16px rgba(59, 130, 246, 0.6);
        }
        /* Floating Buttons */
        .top-btn {
            position: fixed;
            bottom: 30px;
            right: 30px;
            background: #3b82f6;
            color: white;
            padding: 10px 15px;
            border-radius: 50px;
            text-decoration: none;
            font-weight: bold;
            box-shadow: 0 4px 12px rgba(0,0,0,0.5);
            z-index: 99999;
            transition: background 0.3s;
        }
        .top-btn:hover {
            background: #1d4ed8;
            color: white;
        }
        .bottom-btn {
            position: fixed;
            top: 20px;
            right: 20px;
            background: rgba(59, 130, 246, 0.2);
            border: 1px solid #3b82f6;
            color: #60a5fa;
            padding: 6px 12px;
            border-radius: 20px;
            text-decoration: none;
            font-weight: 600;
            font-size: 0.85rem;
            z-index: 99999;
            backdrop-filter: blur(5px);
        }
        .bottom-btn:hover {
            background: #3b82f6;
            color: white;
        }
        @media screen and (max-width: 768px) {
            .stChatInput {
                position: fixed !important;
                bottom: 10px !important;
                left: 10px !important;
                right: 120px !important;
                background-color: #0f172a !important;
                z-index: 999999 !important;
            }
        }
    </style>

    <!-- Anchors for Scrolling -->
    <div id="top-anchor"></div>
    <div id="bottom-anchor"></div>

    <!-- Floating Scroll Buttons -->
    <a href="#bottom-anchor" class="bottom-btn">👇 Go to Bottom</a>
    <a href="#top-anchor" class="top-btn">⬆️ Top</a>
""",
    unsafe_allow_html=True,
)

# --- API Configuration ---
genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
os.environ["REPLICATE_API_TOKEN"] = st.secrets["REPLICATE_API_TOKEN"]

# --- Supabase Configuration ---
url: str = st.secrets["SUPABASE_URL"]
key: str = st.secrets["SUPABASE_KEY"]
supabase: Client = create_client(url, key)

# --- SYSTEM INSTRUCTION FOR PURE MALAYALAM ---
SYSTEM_INSTRUCTION = """
You are the AI assistant for KPSPOINT AI Studio. 
Rules:
1. Always reply in Pure Malayalam script (മലയാളം ലിപിയിൽ മാത്രം) if the user asks in Malayalam or Manglish.
2. If asked in English, reply in English.
3. Be helpful, precise, and polite.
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
        width=180,
    )
    st.markdown("### 💎 KPSPOINT AI Studio")
    st.markdown("---")

    st.subheader("🔐 User Authentication")
    user_email = st.text_input("Enter your email:")

    if user_email:
        credits = get_user_credits(user_email)
        st.success(f"Logged in as:\n`{user_email}`")
        st.metric("💎 Available Credits", credits)

        st.markdown("---")
        st.subheader("💳 Instant Recharge")
        st.write("**Special Offer:** ₹100 = 10 Credits")

        st.markdown("#### 📱 UPI Scan & Pay")
        qr_buffer = generate_upi_qr()
        st.image(qr_buffer, width=160)
        st.code("shoukathali.kalathingalpalliyali@federal", language=None)

        st.markdown("---")
        st.markdown("#### 🌍 International Payments")
        st.link_button("Pay via PayPal 💵", "https://paypal.me/kpyard")

        st.markdown("---")
        st.write("📸 **Send payment screenshot to:**")
        st.write("**WhatsApp:** +91 88487 03120")
        st.write("⚡ Instant Credit Update!")

# --- Main App UI ---
if not user_email:
    st.markdown(
        """
        <div style='text-align: center; padding: 40px;'>
            <h1 style='color: #60a5fa; font-size: 2.5rem;'>🚀 Welcome to KPSPOINT AI Studio</h1>
            <p style='color: #94a3b8; font-size: 1.1rem;'>Please enter your email in the sidebar to access advanced AI models.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.stop()

credits = get_user_credits(user_email)

# --- Premium Mode Selection ---
ai_mode = st.radio(
    "Select AI Studio Module:",
    [
        "💬 Gemini AI Chat & Voice",
        "🎨 Pro Image Studio (Flux & Ideogram)",
        "🎥 Cinematic Video Studio (Wan 2.1)",
    ],
    horizontal=True,
)

st.markdown("---")

# ==================== 1. AI CHAT & VOICE ====================
if ai_mode == "💬 Gemini AI Chat & Voice":
    st.markdown("### 🤖 Advanced AI Assistant & Voice Chat")
    st.info("ℹ️ **Billing Info:** 0.1 Credit per interaction (10 chats = 1 Credit).")

    if credits <= 0:
        st.error("❌ 0 Credits left! Please recharge from the sidebar.")
        st.stop()

    if "messages" not in st.session_state:
        st.session_state.messages = []

    if "chat_session" not in st.session_state:
        st.session_state.chat_session = model.start_chat(history=[])

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "user" and message.get("is_audio"):
                st.audio(message["content"])
            else:
                st.markdown(message["content"])

    st.markdown("#### 🎙️ Voice Query")
    audio_value = st.audio_input("Record your voice:")

    if audio_value is not None:
        if st.button("🚀 Process Voice"):
            if credits < 0.1:
                st.error("❌ Insufficient credits!")
            else:
                audio_bytes = audio_value.getvalue()
                st.session_state.messages.append({"role": "user", "content": audio_bytes, "is_audio": True})
                with st.chat_message("user"):
                    st.audio(audio_bytes)

                with st.spinner("💎 AI is analyzing voice..."):
                    try:
                        response = model.generate_content([
                            {"mime_type": "audio/wav", "data": audio_bytes},
                            "Listen to this audio query and answer accordingly in Pure Malayalam script.",
                        ])
                        ai_reply = response.text
                        with st.chat_message("assistant"):
                            st.markdown(ai_reply)
                        st.session_state.messages.append(
                            {"role": "assistant", "content": ai_reply, "is_audio": False}
                        )
                        deduct_credits(user_email, 0.1)
                    except Exception as e:
                        st.error(f"Error: {e}")

    prompt = st.chat_input("Type your message here...")
    if prompt:
        if credits < 0.1:
            st.error("❌ Insufficient credits!")
        else:
            st.session_state.messages.append({"role": "user", "content": prompt, "is_audio": False})
            with st.chat_message("user"):
                st.markdown(prompt)

            with st.spinner("💎 AI is thinking..."):
                try:
                    response = st.session_state.chat_session.send_message(prompt)
                    ai_reply = response.text
                    with st.chat_message("assistant"):
                        st.markdown(ai_reply)
                    st.session_state.messages.append(
                        {"role": "assistant", "content": ai_reply, "is_audio": False}
                    )
                    deduct_credits(user_email, 0.1)
                except Exception as e:
                    st.error(f"Error: {e}")

# ==================== 2. PRO IMAGE STUDIO ====================
elif ai_mode == "🎨 Pro Image Studio (Flux & Ideogram)":
    if credits <= 0:
        st.error("❌ 0 Credits left! Please recharge from the sidebar.")
        st.stop()

    st.markdown("### 🎨 Pro Image Generation Studio")
    st.write("Create stunning, studio-grade visuals powered by top-tier generative models.")

    image_model_choice = st.selectbox(
        "Select Generative Model:",
        ("⚡ FLUX Schnell (1 Credit - ₹10)", "🔥 FLUX 1.1 Pro (1 Credit - ₹10)", "🎨 Ideogram v3 Quality (2 Credits - ₹20)")
    )

    img_prompt = st.text_area(
        "Enter detailed prompt:", placeholder="e.g., Cinematic portrait of a cyberpunk samurai, neon lighting, 8k resolution..."
    )

    if "Schnell" in image_model_choice:
        model_id = "black-forest-labs/flux-schnell"
        image_cost = 1
    elif "Pro" in image_model_choice:
        model_id = "black-forest-labs/flux-1.1-pro"
        image_cost = 1
    else:
        model_id = "ideogram-ai/ideogram-v3-quality"
        image_cost = 2

    st.markdown(f"💎 **Required Credits:** `{image_cost} Credit(s)`")

    if st.button("✨ Generate Masterpiece", key="btn_gen_img"):
        if not img_prompt.strip():
            st.warning("Please enter a prompt first!")
        elif credits < image_cost:
            st.error(f"❌ You need at least {image_cost} credit(s)!")
        else:
            with st.spinner("💎 Crafting your image with AI... Please wait..."):
                try:
                    output = replicate.run(
                        model_id,
                        input={"prompt": img_prompt.strip()}
                    )
                    image_url = output[0] if isinstance(output, list) else output

                    st.image(image_url, caption="Generated Masterpiece", use_container_width=True)
                    deduct_credits(user_email, image_cost)
                    st.success(f"✅ Success! {image_cost} credit(s) deducted.")
                except Exception as e:
                    st.error(f"Error: {e}")

# ==================== 3. CINEMATIC VIDEO STUDIO ====================
elif ai_mode == "🎥 Cinematic Video Studio (Wan 2.1)":
    if credits <= 0:
        st.error("❌ 0 Credits left! Please recharge from the sidebar.")
        st.stop()

    st.markdown("### 🎥 Cinematic Video Generation Studio")
    st.write("Turn your text prompts into cinematic, high-definition AI videos using Wan 2.1.")

    quality_choice = st.selectbox(
        "Select Resolution & Tier:",
        ("⚡ Standard - 480p (2 Credits/sec)", "🎬 Cinematic HD - 720p (4 Credits/sec)")
    )

    video_duration = st.slider("Select Duration (Seconds):", min_value=3, max_value=10, value=5)

    if "480p" in quality_choice:
        video_model_id = "wavespeedai/wan-2.1-i2v-480p"
        required_credits = video_duration * 2
    else:
        video_model_id = "wavespeedai/wan-2.1-i2v-720p"
        required_credits = video_duration * 4

    st.markdown(f"💎 **Total Cost:** `{required_credits} Credits` (₹{required_credits * 10})")

    video_prompt = st.text_input(
        "Enter cinematic prompt:", placeholder="e.g., Drone shot flying through snowy mountain peaks at sunset, photorealistic..."
    )

    if st.button("🎬 Render AI Video", key="btn_t2v"):
        if not video_prompt.strip():
            st.warning("Please enter a prompt first!")
        elif credits < required_credits:
            st.error(f"❌ You need at least {required_credits} credits!")
        else:
            with st.spinner("💎 Rendering cinematic video... This may take up to a minute..."):
                try:
                    output = replicate.run(
                        video_model_id,
                        input={"prompt": video_prompt.strip()}
                    )
                    video_url = output

                    st.video(video_url)
                    deduct_credits(user_email, required_credits)
                    st.success(f"✅ Video rendered & {required_credits} credits deducted!")
                except Exception as e:
                    st.error(f"Error: {e}")

    # --- Bottom Anchor for Scroll ---
    st.markdown("<div id='bottom-anchor'></div>", unsafe_allow_html=True)
