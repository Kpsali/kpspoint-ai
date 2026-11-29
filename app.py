import io
import os
import google.generativeai as genai
from PIL import Image
import qrcode
import replicate
import streamlit as st
from supabase import Client, create_client

# --- Page Configuration & Styling (Mobile Optimized & Premium Look) ---
st.set_page_config(
    page_title="KPSPOINT AI Studio", page_icon="🚀", layout="centered"
)

# Custom CSS for Mobile Responsive, Voice button & Fixed Chat Input Style
st.markdown(
    """
    <style>
        /* Main background & Font */
        .stApp {
            background-color: #0e1117;
            color: #ffffff;
        }

        /* Ensure Streamlit header/menu elements don't get messed up */
        header[data-testid="stHeader"] {
            background: transparent !important;
        }

        /* Premium card styling */
        .card {
            background: #1e212b;
            padding: 20px;
            border-radius: 12px;
            border: 1px solid #30363d;
            margin-bottom: 20px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        }

        /* Custom styling for Voice button simulation container */
        .voice-box {
            background: #161b22;
            padding: 10px;
            border-radius: 8px;
            border: 1px solid #30363d;
            margin-bottom: 10px;
        }

        /* Mobile Responsive adjustments for chat input & overlapping issues */
        @media screen and (max-width: 768px) {
            .stChatInput {
                position: fixed !important;
                bottom: 15px !important;
                left: 10px !important;
                right: 105px !important;
                padding: 5px !important;
                background-color: #0e1117 !important;
                z-index: 999999 !important;
            }
            .main .block-container {
                padding-bottom: 130px !important;
            }
        }
    </style>
""",
    unsafe_allow_html=True,
)

# --- API Configuration ---
genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
# Using gemini-1.5-flash as it's the standard stable model for chat & history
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
        st.error(f"Database Error: {e}")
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


# --- Sidebar UI (Logo, Login, Payments) ---
with st.sidebar:
    st.image(
        "https://kpspoint.com/cdn/shop/files/kpspoint.kpkpkp.png?v=1785303809&width=500",
        width=180,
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

        # UPI QR Code
        st.markdown("#### 📱 UPI Scan & Pay")
        qr_buffer = generate_upi_qr()
        st.image(qr_buffer, width=160)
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
if ai_mode == "💬 AI CHAT & File Analyzer":
    st.title("🤖 AI Assistant & Voice Chat")

    # 1. സെഷൻ സ്റ്റേറ്റിൽ ചാറ്റ് ഹിസ്റ്ററി ഇല്ലെങ്കിൽ തുടങ്ങുക
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # 2. പഴയ മെസ്സേജുകൾ സ്ക്രീനിൽ കാണിക്കുക
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # --- Attachment Options & Voice Chat Component ---
    with st.container():
        col1, col2 = st.columns([1, 1])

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

    # Native JavaScript Voice-to-Text Speech Recognition Widget
    st.markdown(
        """
        <div class="voice-box">
            <p style="font-size: 13px; margin-bottom: 5px; color: #8b949e;">🎙️ <b>Voice Chat Feature:</b> Click the button below to speak your prompt.</p>
            <button onclick="startVoiceRecognition()" style="background-color: #238636; color: white; border: none; padding: 8px 16px; border-radius: 6px; cursor: pointer; font-weight: bold;">🎤 Start Speaking</button>
            <span id="voiceStatus" style="margin-left: 10px; font-size: 13px; color: #58a6ff;"></span>
            <input type="text" id="voiceOutput" placeholder="Spoken text will appear here..." style="width: 100%; margin-top: 8px; background: #0d1117; border: 1px solid #30363d; color: white; padding: 6px; border-radius: 4px;" readonly/>
        </div>

        <script>
            function startVoiceRecognition() {
                const statusEl = document.getElementById('voiceStatus');
                const outputEl = document.getElementById('voiceOutput');

                if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
                    alert('Speech Recognition is not supported in this browser. Try Chrome or Safari.');
                    return;
                }

                const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
                const recognition = new SpeechRecognition();

                recognition.lang = 'en-US';
                recognition.interimResults = false;
                recognition.maxAlternatives = 1;

                statusEl.innerText = "Listening... Speak now!";

                recognition.onresult = function(event) {
                    const speechResult = event.results[0][0].transcript;
                    outputEl.value = speechResult;
                    statusEl.innerText = "Captured! Copy text or paste to chat input.";
                };

                recognition.onerror = function(event) {
                    statusEl.innerText = "Error occurred in recognition: " + event.error;
                };

                recognition.onend = function() {
                    if(statusEl.innerText.includes("Listening")) {
                        statusEl.innerText = "Stopped listening.";
                    }
                };

                recognition.start();
            }
        </script>
    """,
        unsafe_allow_html=True,
    )

    # 3. യൂസർ പുതിയ ചോദ്യം ചോദിക്കുമ്പോൾ
    prompt = st.chat_input("Ask AI anything...")
    active_file = uploaded_file if uploaded_file else camera_photo

    if prompt or active_file:
        input_text = prompt if prompt else "Analyze this attachment."

        file_to_send = None
        if active_file:
            if isinstance(active_file, Image.Image):
                file_to_send = active_file
            else:
                try:
                    file_to_send = Image.open(active_file)
                except Exception:
                    file_to_send = active_file

        # യൂസറുടെ ചോദ്യം ഹിസ്റ്ററിയിലേക്ക് ചേർക്കുക
        st.session_state.messages.append(
            {"role": "user", "content": input_text}
        )
        with st.chat_message("user"):
            st.markdown(input_text)
            if active_file:
                try:
                    st.image(active_file, width=200)
                except Exception:
                    st.write(
                        f"📎 Attached File: {getattr(active_file, 'name', 'File')}"
                    )

        # 4. AI-ക്ക് മറുപടി ഉണ്ടാക്കാൻ ജെമിനി ചാറ്റ് സെഷൻ ഉപയോഗിക്കുക
        with st.chat_message("assistant"):
            with st.spinner("⏳ AI is thinking..."):
                try:
                    # Gemini-യുടെ ഹിസ്റ്ററി ഫോർമാറ്റിലേക്ക് മാറ്റുന്നു
                    gemini_history = [
                        {
                            "role": (
                                "user"
                                if m["role"] == "user"
                                else "model"
                            ),
                            "content": m["content"],
                        }
                        for m in st.session_state.messages[:-1]
                    ]

                    chat_session = model.start_chat(history=gemini_history)

                    if file_to_send:
                        response = chat_session.send_message(
                            [file_to_send, input_text]
                        )
                    else:
                        response = chat_session.send_message(input_text)

                    ai_response = response.text
                    st.markdown(ai_response)

                    # 5. AI-യുടെ മറുപടിയും ഹിസ്റ്ററിയിലേക്ക് സേവ് ചെയ്യുക
                    st.session_state.messages.append(
                        {"role": "assistant", "content": ai_response}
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
