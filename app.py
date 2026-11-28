import streamlit as st

st.set_page_config(page_title="My AI App", layout="centered")

# --- CUSTOM CSS FOR UI FIXES ---
st.markdown(
    """
    <style>
        /* 1. Chat input (Typing bar) bottom-il fix cheyyanum shape marranum */
        .stChatInput {
            position: fixed;
            bottom: 20px;
            z-index: 100;
        }

        /* 2. Streamlit buttons-ne bottom-il fix cheyyunna div */
        .fixed-buttons-container {
            position: fixed;
            bottom: 85px; /* Chat input-num mukalil varan */
            left: 0;
            right: 0;
            z-index: 99;
            display: flex;
            justify-content: center;
            gap: 10px;
            background-color: transparent;
            padding: 5px;
        }

        /* App-il ullathokke bottom-il ulla bar-il keri olichu pokathirikkan space edukkanam */
        .block-container {
            padding-bottom: 150px;
        }
    </style>
""",
    unsafe_allow_html=True,
)

# --- App UI Example ---
st.title("AI Assistant 🤖")

# Chat history display cheyyunna sthalam
st.write("Chat messages ivide varum...")

# Dummy chat history to test scrolling
for i in range(5):
    st.write(f"Previous message {i}")

# --- FIXED BUTTONS AT THE BOTTOM (Using Streamlit buttons) ---
# Oru empty container/div vechu buttons-ne athilekk CSS vazhi maattunnu
st.markdown('<div class="fixed-buttons-container">', unsafe_allow_html=True)
col1, col2 = st.columns(
    [1, 1], gap="small"
)  # or st.container use cheyyam

with col1:
    img_btn = st.button("🖼️ Image Generator", use_container_width=True)
with col2:
    vid_btn = st.button("🎥 Video Generator", use_container_html=True)

st.markdown("</div>", unsafe_allow_html=True)

# Button clicks check cheyyaanulla logic
if img_btn:
    st.success("Image Generator click cheythu!")

if vid_btn:
    st.success("Video Generator click cheythu!")

# --- USER CHAT INPUT LOGIC ---
prompt = st.chat_input("Type your message here...")
if prompt:
    st.write(f"User: {prompt}")
import io
import os
import google.generativeai as genai
from PIL import Image
import qrcode
import replicate
import streamlit as st
from supabase import Client, create_client

# --- API Configuration ---
st.title("AI Assistant 🤖")

# Chat history display cheyyunna sthalam
st.write("Chat messages ivide varum...")

# Dummy chat history to test scrolling
for i in range(5):
    st.write(f"Previous message {i}")

# --- FIXED BUTTONS AT THE BOTTOM (Using Streamlit buttons) ---
# Oru empty container/div vechu buttons-ne athilekk CSS vazhi maattunnu
st.markdown('<div class="fixed-buttons-container">', unsafe_allow_html=True)
col1, col2 = st.columns(
    [1, 1], gap="small"
)  # or st.container use cheyyam

with col1:
    img_btn = st.button("🖼️ Image Generator", use_container_width=True)
with col2:
    vid_btn = st.button("🎥 Video Generator", use_container_html=True)

st.markdown("</div>", unsafe_allow_html=True)

# Button clicks check cheyyaanulla logic
if img_btn:
    st.success("Image Generator click cheythu!")

if vid_btn:
    st.success("Video Generator click cheythu!")

# --- USER CHAT INPUT LOGIC ---
prompt = st.chat_input("Type your message here...")
if prompt:
    st.write(f"User: {prompt}")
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


# --- Main App UI ---
st.set_page_config(
    page_title="kpspoint AI Studio", page_icon="🚀", layout="wide"
)

# --- CSS Styling to Fix Chat Bar and Layout ---
st.markdown(
    """
    <style>
        /* Chat input-നെ സൈഡ്‌ബാറിന് പുറത്ത്, മെയിൻ സ്ക്രീനിൽ മാത്രം ഒതുക്കി നിർത്താൻ */
        div[data-testid="stChatInput"] {
            position: fixed;
            bottom: 120px;
            z-index: 999;
        }

        /* വലിയ ടെക്സ്റ്റ് ടൈപ്പ് ചെയ്യുമ്പോൾ പുറത്തേക്ക് പോകാതിരിക്കാൻ */
        div[data-testid="stChatInput"] textarea {
            white-space: pre-wrap !important;
            word-break: break-word !important;
        }

        /* ചാറ്റ് ബോക്സിന് താഴെ സ്ഥലം നൽകുക */
        .main .block-container {
            padding-bottom: 120px;
        }
    </style>
""",
    unsafe_allow_html=True,
)

st.sidebar.title("🔐 Login / Sign Up")
user_email = st.sidebar.text_input("Enter your email to start:")

if user_email:
    credits = get_user_credits(user_email)
    st.sidebar.success(f"Logged in as: {user_email}")
    st.sidebar.metric("💰 Your Credits", credits)

    # Recharge Button
    st.sidebar.markdown("---")
    if st.sidebar.button("💳 Recharge Credits"):
        st.sidebar.subheader("📱 Scan & Pay")
        qr_buffer = generate_upi_qr()
        st.sidebar.image(qr_buffer, width=200)
        st.sidebar.code(
            "shoukathali.kalathingalpalliyali@federal", language=None
        )
        st.sidebar.markdown("---")
        st.sidebar.markdown("**🌍 International Users:**")
        st.sidebar.link_button(
            "Pay via PayPal 💵", "https://paypal.me/kpyard"
        )
        st.sidebar.markdown("---")
        st.sidebar.write("📸 **After payment**, send screenshot to:")
        st.sidebar.write("**WhatsApp:** +91 88487 03120")
        st.sidebar.write("We'll add your credits within 5 minutes! ⚡")

    # No credits check
    if credits <= 0:
        st.sidebar.error("❌ No credits left!")
        st.sidebar.markdown("---")
        st.sidebar.subheader("💳 Recharge Credits")
        st.sidebar.write("**Price:** ₹100 = 10 Credits")

        st.sidebar.markdown("#### 📱 Scan & Pay")
        qr_buffer = generate_upi_qr()
        st.sidebar.image(qr_buffer, width=200)

        st.sidebar.code(
            "shoukathali.kalathingalpalliyali@federal", language=None
        )

        st.sidebar.markdown("---")
        st.sidebar.markdown("**🌍 International Users:**")
        st.sidebar.link_button(
            "Pay via PayPal 💵", "https://paypal.me/kpyard"
        )

        st.sidebar.markdown("---")
        st.sidebar.write("📸 **After payment**, send screenshot to:")
        st.sidebar.write("**WhatsApp:** +91 88487 03120")
        st.sidebar.write("We'll add your credits within 5 minutes! ⚡")
        st.stop()

    # Tabs Setup
    tab1, tab2, tab3 = st.tabs(
        ["💬 AI Chat", "🎨 Image Generator", "🎥 Video Generator"]
    )

    # ==================== TAB 1: CHAT ====================
    with tab1:
        st.title("🤖 kpspoint AI Assistant")
        st.write(
            "ചോദിക്കൂ, ചിത്രങ്ങൾ അപ്‌ലോഡ് ചെയ്യൂ, അനലൈസ് ചെയ്യൂ! (സൗജന്യം) | Ask questions, upload images & analyze for FREE!"
        )

        if "messages" not in st.session_state:
            st.session_state.messages = []

        # Chat container to make messages scrollable
        chat_container = st.container()
        with chat_container:
            for message in st.session_state.messages:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])

        uploaded_file = st.file_uploader(
            "Upload an image or file (Optional) | ഒരു ചിത്രമോ ഫയലോ അപ്‌ലോഡ് ചെയ്യുക",
            type=["jpg", "jpeg", "png", "pdf", "txt"],
        )

        prompt = st.chat_input(
            "Type your question here... | നിങ്ങളുടെ ചോദ്യം ഇവിടെ ടൈപ്പ് ചെയ്യുക..."
        )

        if prompt or uploaded_file:
            file_to_send = None
            if uploaded_file:
                if uploaded_file.type.startswith("image/"):
                    file_to_send = Image.open(uploaded_file)
                else:
                    file_to_send = uploaded_file.read()

            user_text = (
                prompt
                if prompt
                else "Analyze this file/image | ഈ ഫയൽ/ചിത്രം അനലൈസ് ചെയ്യുക"
            )

            st.session_state.messages.append(
                {"role": "user", "content": user_text}
            )
            with chat_container:
                with st.chat_message("user"):
                    st.markdown(user_text)
                    if file_to_send and uploaded_file.type.startswith("image/"):
                        st.image(file_to_send, caption="Uploaded Image")

                with st.chat_message("assistant"):
                    with st.spinner("⏳ AI ചിന്തിക്കുന്നു... | AI is thinking..."):
                        try:
                            if file_to_send:
                                response = model.generate_content(
                                    [file_to_send, user_text]
                                )
                            else:
                                response = model.generate_content(user_text)
                            st.markdown(response.text)
                            st.session_state.messages.append(
                                {"role": "assistant", "content": response.text}
                            )
                        except Exception as e:
                            st.error(f"Error: {e}")

    # ==================== TAB 2: IMAGE GENERATOR ====================
    with tab2:
        st.title("🎨 AI Image Generator")
        st.write(
            "Generate stunning images just by typing a prompt! (Costs 1 Credit) | ഒരു പ്രോംപ്റ്റ് നൽകി മനോഹരമായ ചിത്രങ്ങൾ ഉണ്ടാക്കുക! (1 ക്രെഡിറ്റ്)"
        )

        img_prompt = st.text_input(
            "Enter image description (in English):",
            placeholder="e.g., A futuristic city with flying cars, cyberpunk style, 8k resolution",
            key="image_prompt",
        )

        if st.button("Generate Image 🖼️", key="btn_generate_image"):
            if not img_prompt.strip():
                st.warning("Please enter a description!")
            elif credits < 1:
                st.error("❌ You need at least 1 credit to generate an image.")
            else:
                with st.spinner("⏳ Generating image..."):
                    try:
                        output = replicate.run(
                            "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
                            input={"prompt": img_prompt.strip()},
                        )
                        st.session_state["generated_img"] = get_image_bytes(
                            output
                        )
                        deduct_credits(user_email, 1)
                        st.success("✅ Image generated successfully!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {repr(e)}")

        if st.session_state.get("generated_img"):
            st.image(
                st.session_state["generated_img"], caption="Generated Image"
            )

    # ==================== TAB 3: VIDEO GENERATOR ====================
    with tab3:
        st.title("🎥 AI Video Generator")
        st.write(
            "Generate short cinematic clips and reels! (Costs 5 Credits) | സിനിമാറ്റിക് വീഡിയോകൾ ഉണ്ടാക്കുക! (5 ക്രെഡിറ്റ്)"
        )

        video_prompt = st.text_input(
            "Enter video description (in English):",
            placeholder="e.g., A futuristic car driving through a neon city at night, cinematic lighting, 4k",
            key="video_prompt_input",
        )

        if st.button("Generate Video 🎬", key="btn_generate_video"):
            if not video_prompt.strip():
                st.warning("Please enter a description!")
            elif credits < 5:
                st.error("❌ You need at least 5 credits to generate a video.")
            else:
                with st.spinner(
                    "⏳ Generating video... This may take 1-2 minutes..."
                ):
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
else:
    st.info("👈 Please enter your email in the sidebar to access the AI Studio.")
