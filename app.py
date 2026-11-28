import io
import os
import google.generativeai as genai
from PIL import Image
import qrcode
import replicate
import streamlit as st
from supabase import Client, create_client

    <!-- Camera Button (Requests Permission) -->
    <button class="action-btn" onclick="openCamera()" title="Camera">📷</button>

    <!-- Typing Input -->
    <input type="text" class="chat-input" id="userInput" placeholder="Type a message...">

    <!-- Voice Mic Button (Appears/Active when needed) -->
    <button class="action-btn" id="micBtn" onclick="startVoice()" title="Voice Mic" style="display:none;">🎤</button>

    <!-- Send Button -->
    <button class="action-btn" onclick="sendMessage()" title="Send">📤</button>
</div>

<!-- Hidden Video element for Camera -->
<div id="cameraContainer" style="display:none; text-align:center; margin-top:10px;">
    <video id="video" width="100%" autoplay playsinline style="border-radius:10px; max-height: 300px;"></video>
    <button onclick="closeCamera()" style="margin-top:5px; background:red; color:white; border:none; padding:5px 10px; border-radius:5px;">Close Camera</button>
</div>

<script>
    // Plus button click cheythal Mic button toggle cheyyan (or options kaanikkan)
    function toggleMenu() {
        var mic = document.getElementById('micBtn');
        if (mic.style.display === 'none') {
            mic.style.display = 'block';
        } else {
            mic.style.display = 'none';
        }
    }

    // Camera Permission and Opening
    function openCamera() {
        var container = document.getElementById('cameraContainer');
        var video = document.getElementById('video');
        container.style.display = 'block';

        // Browser permission chodikkum
        navigator.mediaDevices.getUserMedia({ video: true })
            .then(function(stream) {
                video.srcObject = stream;
            })
            .catch(function(err) {
                alert("Camera permission denied or not available!");
                container.style.display = 'none';
            });
    }

    // Close Camera
    function closeCamera() {
        var container = document.getElementById('cameraContainer');
        var video = document.getElementById('video');
        var stream = video.srcObject;
        if (stream) {
            var tracks = stream.getTracks();
            tracks.forEach(track => track.stop());
        }
        container.style.display = 'none';
    }

    // Voice Mic function
    function startVoice() {
        alert("Voice recording activated! (Speech Recognition can be integrated here)");
    }

    function sendMessage() {
        var text = document.getElementById('userInput').value;
        if(text.trim() !== "") {
            alert("Message sent: " + text);
            document.getElementById('userInput').value = "";
        }
    }
</script>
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
    # Logo Add ചെയ്യാം (നിങ്ങളുടെ ലോഗോ ഇമേജ് ലോക്കലിൽ ഉണ്ടെങ്കിൽ 'logo.png' നൽകുക അല്ലെങ്കിൽ എമോജി ഉപയോഗിക്കാം)
    st.image(
        "https://kpspoint.com/cdn/shop/files/kpspoint.kpkpkp.png?v=1785303809&width=500", width=500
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

# --- Mode Selection (Instead of Tabs, Using Selectbox or Radio for Bottom Bar features) ---
st.markdown(
    "### 🌟 Select AI Mode", unsafe_allow_html=True
)  # Top cleaner look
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

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Bottom Plus Button / Attachment Options Expander
    with st.expander("➕ Click here to attach File, Photo, Voice, or Camera"):
        col1, col2 = st.columns(2)
        with col1:
            uploaded_file = st.file_uploader(
                "Upload File/Image", type=["jpg", "jpeg", "png", "pdf", "txt"]
            )
        with col2:
            camera_photo = st.camera_input("Take a Photo")

        voice_note = st.audio_input("Record Voice Message")

    prompt = st.chat_input("Type your message here...")

    active_file = uploaded_file or camera_photo

    if prompt or active_file or voice_note:
        file_to_send = None
        input_text = prompt if prompt else "Analyze this attachment."

        if active_file:
            if hasattr(active_file, "type") and active_file.type.startswith(
                "image/"
            ):
                file_to_send = Image.open(active_file)
            else:
                file_to_send = active_file.read()

        st.session_state.messages.append(
            {"role": "user", "content": input_text}
        )
        with st.chat_message("user"):
            st.markdown(input_text)
            if active_file:
                if hasattr(active_file, "type") and active_file.type.startswith(
                    "image/"
                ):
                    st.image(active_file, width=200)

        with st.chat_message("assistant"):
            with st.spinner("⏳ AI is thinking..."):
                try:
                    if file_to_send:
                        response = model.generate_content(
                            [file_to_send, input_text]
                        )
                    else:
                        response = model.generate_content(input_text)

                    st.markdown(response.text)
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
