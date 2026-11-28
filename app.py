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

# --- PREMIUM CUSTOM CSS ---
st.markdown(
    """
    <style>
        /* Global Background & Font Styling */
        .stApp {
            background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
            color: #f8fafc;
        }

        /* Sidebar Styling */
        [data-testid="stSidebar"] {
            background-color: #090d16;
            border-right: 1px solid #1e293b;
        }

        /* Premium Glass Cards */
        .css-1r6slb0, .stTabs [data-baseweb="tab-panel"] {
            background: rgba(30, 41, 59, 0.7);
            backdrop-filter: blur(10px);
            border-radius: 16px;
            padding: 20px;
            border: 1px solid rgba(255, 255, 255, 0.1);
        }

        /* Tabs Styling */
        .stTabs [data-baseweb="tab-list"] {
            gap: 10px;
        }
        .stTabs [data-baseweb="tab"] {
            background-color: #1e293b;
            border-radius: 8px;
            color: white;
            padding: 10px 20px;
            font-weight: 600;
        }
        .stTabs [aria-selected="true"] {
            background: linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%) !important;
        }

        /* FIXED VERTICAL CHAT INPUT BAR AT THE BOTTOM */
        .stChatInput {
            position: fixed !important;
            bottom: 20px !important;
            left: 50% !important;
            transform: translateX(-50%) !important;
            width: 90% !important;
            max-width: 800px !important;
            z-index: 999999 !important;
            background: rgba(15, 23, 42, 0.9) !important;
            backdrop-filter: blur(12px) !important;
            border-radius: 14px !important;
            padding: 5px !important;
            box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37) !important;
            border: 1px solid rgba(59, 130, 246, 0.3) !important;
        }

        .stChatInput textarea {
            color: white !important;
            border-radius: 10px !important;
        }

        /* Buttons Premium Look */
        .stButton button {
            background: linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%);
            color: white;
            border-radius: 10px;
            padding: 10px 20px;
            font-weight: bold;
            border: none;
            box-shadow: 0 4px 12px rgba(59, 130, 246, 0.4);
            transition: all 0.3s ease;
        }
        .stButton button:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 16px rgba(59, 130, 246, 0.6);
        }
    </style>
""",
    unsafe_allow_html=True,
)

# --- API Configuration ---
genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
model = genai.GenerativeModel("gemini-3.5-flash-lite")  # Updated stable memory model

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


# --- Sidebar UI: Login & Credits ---
st.sidebar.title("🔐 KPSPOINT AI")
user_email = st.sidebar.text_input("Enter your email to start:")

if user_email:
    credits = get_user_credits(user_email)
    st.sidebar.success(f"Logged in: {user_email}")
    st.sidebar.metric("💰 Your Credits", credits)

    st.sidebar.markdown("---")
    if st.sidebar.button("💳 Recharge Credits"):
        st.sidebar.subheader("📱 Scan & Pay")
        qr_buffer = generate_upi_qr()
        st.sidebar.image(qr_buffer, width=180)
        st.sidebar.code(
            "shoukathali.kalathingalpalliyali@federal", language=None
        )
        st.sidebar.link_button(
            "Pay via PayPal 💵", "https://paypal.me/kpyard"
        )
        st.sidebar.write("📸 Send screenshot to WhatsApp: +91 88487 03120")

    if credits <= 0:
        st.sidebar.error("❌ No credits left! Please recharge.")
        st.stop()

    # --- MAIN TABS ---
    tab1, tab2, tab3 = st.tabs(
        ["💬 AI Chat & Files", "🎨 Image Generator", "🎥 Video Generator"]
    )

    # ==================== TAB 1: CHAT WITH MEMORY & FILE UPLOAD ====================
    with tab1:
        st.markdown("### 🤖 Advanced AI Assistant (Memory Enabled)")
        st.write(
            "ചോദിക്കൂ, ഫയലുകൾ/ചിത്രങ്ങൾ അപ്‌ലോഡ് ചെയ്ത് വിശകലനം ചെയ്യൂ! | Ask, upload files & chat with complete memory."
        )

        # Session State Initialization
        if "messages" not in st.session_state:
            st.session_state.messages = []

        if "gemini_raw_history" not in st.session_state:
            st.session_state.gemini_raw_history = []

        # Gemini Chat Session with Memory
        chat = model.start_chat(history=st.session_state.gemini_raw_history)

        # Display Chat History
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if "image" in message and message["image"]:
                    st.image(message["image"], width=300)

        # File Upload Option inside Chat Tab
        uploaded_file = st.file_uploader(
            "📎 Upload File / Image for Analysis",
            type=["jpg", "jpeg", "png", "pdf", "txt"],
        )

        # Chat Input Bar (Sticky at Bottom)
        prompt = st.chat_input("Type your message here...")

        if prompt or uploaded_file:
            file_to_send = None
            img_to_display = None

            if uploaded_file:
                if uploaded_file.type.startswith("image/"):
                    file_to_send = Image.open(uploaded_file)
                    img_to_display = file_to_send
                else:
                    file_to_send = uploaded_file.read()

            user_text = (
                prompt
                if prompt
                else "Analyze this attached file/image. | ഈ ഫയൽ/ചിത്രം പരിശോധിക്കുക."
            )

            # Append & Display User Message
            st.session_state.messages.append(
                {"role": "user", "content": user_text, "image": img_to_display}
            )
            with st.chat_message("user"):
                st.markdown(user_text)
                if img_to_display:
                    st.image(img_to_display, width=300)

            # Generate AI Response
            with st.chat_message("assistant"):
                with st.spinner("✨ AI is thinking..."):
                    try:
                        if file_to_send:
                            response = chat.send_message(
                                [file_to_send, user_text]
                            )
                        else:
                            response = chat.send_message(user_text)

                        st.markdown(response.text)

                        # Save Assistant Message & Update Raw History for Memory
                        st.session_state.messages.append(
                            {"role": "model", "content": response.text}
                        )
                        st.session_state.gemini_raw_history = chat.history

                    except Exception as e:
                        st.error(f"Error: {e}")

    # ==================== TAB 2: IMAGE GENERATOR ====================
    with tab2:
        st.markdown("### 🎨 AI Image Studio")
        st.write(
            "Transform your imagination into breathtaking images. (Cost: 1 Credit)"
        )

        img_prompt = st.text_input(
            "Enter image prompt:",
            placeholder="e.g., A futuristic cyberpunk city at night, highly detailed, 4k",
        )

        if st.button("Generate Image 🖼️"):
            if not img_prompt.strip():
                st.warning("Please enter a prompt.")
            elif credits < 1:
                st.error("❌ Not enough credits!")
            else:
                with st.spinner("🎨 Creating your masterpiece..."):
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
                        st.error(f"Error: {e}")

        if st.session_state.get("generated_img"):
            st.image(
                st.session_state["generated_img"],
                caption="Generated Artwork",
                use_container_width=True,
            )

    # ==================== TAB 3: VIDEO GENERATOR ====================
    with tab3:
        st.markdown("### 🎥 AI Video Studio")
        st.write("Generate cinematic AI video clips. (Cost: 5 Credits)")

        video_prompt = st.text_input(
            "Enter video prompt:",
            placeholder="e.g., Drone shot of a lush green valley with waterfalls, cinematic",
        )

        if st.button("Generate Video 🎬"):
            if not video_prompt.strip():
                st.warning("Please enter a prompt.")
            elif credits < 5:
                st.error("❌ You need at least 5 credits!")
            else:
                with st.spinner(
                    "⏳ Generating video... This might take 1-2 minutes."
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
    st.info(
        "👈 Please enter your email in the sidebar to unlock the Premium AI Studio."
    )
