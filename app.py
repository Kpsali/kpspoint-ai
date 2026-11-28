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

# --- CUSTOM CSS FOR UI FIXES ---
st.markdown(
    """
    <style>
        /* 1. Chat input (Typing bar) bottom fix and shape change */
        .stChatInput {
            position: fixed;
            bottom: 20px;
            background: white;
            z-index: 100;
        }

        /* Chat input box border radius */
        .stChatInput textarea {
            border-radius: 10px !important;
        }
    </style>
""",
    unsafe_allow_html=True,
)

# --- API Configuration ---
genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
model = genai.GenerativeModel("gemini-3.5-flash-lite")  # Stable model for chat memory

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

    # ==================== TAB 1: CHAT WITH MEMORY ====================
    with tab1:
        st.title("🤖 kpspoint AI Assistant")
        st.write(
            "ചോദിക്കൂ, ചിത്രങ്ങൾ അപ്‌ലോഡ് ചെയ്യൂ, അനലൈസ് ചെയ്യൂ! (Memory Enabled) | Ask questions, upload images & analyze!"
        )

        # Initialize session state for messages and Gemini chat history
        if "messages" not in st.session_state:
            st.session_state.messages = []

        if "gemini_history" not in st.session_state:
            st.session_state.gemini_history = []

        # Create chat session with history memory
        chat = model.start_chat(
            history=st.session_state.get("gemini_raw_history", [])
        )
        if "gemini_raw_history" not in st.session_state:
            st.session_state.gemini_raw_history = []

        # Display previous messages
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if "image" in message and message["image"]:
                    st.image(message["image"], caption="Uploaded Image")

        uploaded_file = st.file_uploader(
            "Upload an image or file (Optional) | ഒരു ചിത്രമോ ഫയലോ അപ്‌ലോഡ് ചെയ്യുക",
            type=["jpg", "jpeg", "png", "pdf", "txt"],
        )

        prompt = st.chat_input(
            "Type your question here... | നിങ്ങളുടെ ചോദ്യം ഇവിടെ ടൈപ്പ് ചെയ്യുക..."
        )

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
                else "Analyze this file/image | ഈ ഫയൽ/ചിത്രം അനലൈസ് ചെയ്യുക"
            )

            # Append user message to UI state
            st.session_state.messages.append(
                {"role": "user", "content": user_text, "image": img_to_display}
            )
            with st.chat_message("user"):
                st.markdown(user_text)
                if img_to_display:
                    st.image(img_to_display, caption="Uploaded Image")

            with st.chat_message("assistant"):
                with st.spinner("⏳ AI ചിന്തിക്കുന്നു... | AI is thinking..."):
                    try:
                        # Send message to Gemini with memory retention
                        if file_to_send:
                            response = chat.send_message(
                                [file_to_send, user_text]
                            )
                        else:
                            response = chat.send_message(user_text)

                        st.markdown(response.text)

                        # Append assistant message to UI state
                        st.session_state.messages.append(
                            {"role": "model", "content": response.text}
                        )

                        # Update raw history for memory
                        st.session_state.gemini_raw_history = chat.history

                    except Exception as e:
                        st.error(f"Error: {e}")

    # ==================== TAB 2: IMAGE GENERATOR ====================
    with tab2:
        st.title("🎨 AI Image Generator")
        st.write(
            "Generate stunning images just by typing a prompt! (Costs 1 Credit)"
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
            "Generate short cinematic clips and reels! (Costs 5 Credits)"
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
