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
    st.write("Generate amazing videos using Text or Image (Costs 5 Credits)")

    # 1. പ്രോംപ്റ്റ് ഇൻപുട്ട്
    video_prompt = st.text_input(
        "Enter video prompt (Optional if uploading image, but recommended):",
        placeholder="e.g., Cinematic camera movement, high quality",
    )

    # 2. ഇമേജ് അപ്‌ലോഡ് ചെയ്യാനുള്ള ഓപ്ഷൻ (Image-to-Video-യ്ക്ക് വേണ്ടി)
    uploaded_image = st.file_uploader(
        "Upload an image (Leave empty if you only want Text-to-Video):", 
        type=["jpg", "jpeg", "png"]
    )

    if uploaded_image is not None:
        st.image(uploaded_image, caption="Uploaded Image for Video", width=300)
        st.info("ℹ️ Image-to-Video mode activated!")
    else:
        st.info("ℹ️ Text-to-Video mode activated!")

    # 3. സൈസ് സെലക്റ്റ് ചെയ്യാൻ
    size_option = st.selectbox(
        "Select Video Aspect Ratio:",
        (
            "Landscape (1024 x 576) - Default",
            "Portrait / Reels (576 x 1024)",
            "Square (512 x 512)"
        )
    )

    if "576 x 1024" in size_option:
        width, height = 576, 1024
    elif "512 x 512" in size_option:
        width, height = 512, 512
    else:
        width, height = 1024, 576

    if st.button("Generate Video 🎬"):
        if uploaded_image is None and not video_prompt.strip():
            st.warning("Please enter a prompt or upload an image!")
        elif credits < 5:
            st.error("❌ You need at least 5 credits to generate a video.")
        else:
            with st.spinner("⏳ Generating video... Please wait... (This may take a minute)"):
                try:
                    # Stable Video Diffusion (SVD) മോഡലിലേക്കുള്ള ഇൻപുട്ട് ഡാറ്റ
                    input_data = {
                        "prompt": video_prompt.strip() if video_prompt else "high quality, cinematic",
                        "width": width,
                        "height": height,
                        "fps": 6,
                        "motion_bucket_id": 127,
                        "cond_aug": 0.02
                    }

                    # ഉപയോക്താവ് ചിത്രം അപ്‌ലോഡ് ചെയ്തിട്ടുണ്ടെങ്കിൽ അത് input_data-യിലേക്ക് ചേർക്കുന്നു
                    if uploaded_image is not None:
                        input_data["input_image"] = uploaded_image

                    # Replicate API കോൾ (Stable Video Diffusion മോഡൽ)
                    output = replicate.run(
                        "stability-ai/stable-video-diffusion:3f0457e4619daac512030b4625b0cdd956494e45d1f87b8d7ef2b2d30801643a",
                        input=input_data,
                    )

                    st.success("Video generated successfully! 🎉")
                    st.video(output)

                    # (ഇവിടെ നിങ്ങളുടെ ഡാറ്റാബേസിൽ നിന്ന് 5 ക്രെഡിറ്റ് കുറയ്ക്കുന്ന കോഡ് നൽകാം)

                except Exception as e:
                    st.error(f"An error occurred: {e}")
