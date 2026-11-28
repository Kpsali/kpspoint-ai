# --- NAVIGATION MENU ---
st.sidebar.markdown("---")
app_mode = st.sidebar.radio(
    "📂 Navigation",
    ["💬 AI Chat & Tools", "🎨 Image Generator", "🎥 Video Generator", "⚙️ Settings & Upgrade"]
)

# Low Credit Block
if credits <= 0 and app_mode != "⚙️ Settings & Upgrade":
    st.sidebar.error("❌ No credits left! Please upgrade.")
    app_mode = "⚙️ Settings & Upgrade"

# ==================== TAB 1: CHAT WITH TOOLS ====================
if app_mode == "💬 AI Chat & Tools":
    st.markdown("### 🤖 Advanced AI Assistant & Studio")

    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "gemini_raw_history" not in st.session_state:
        st.session_state.gemini_raw_history = []
    if "library" not in st.session_state:
        st.session_state.library = []

    chat = model.start_chat(history=st.session_state.gemini_raw_history)

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if "image" in message and message["image"]:
                st.image(message["image"], width=300)

    with st.expander("➕ Bottom Toolkit (Image/File Upload, Camera, Voice, Web Search & Library)", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            uploaded_image = st.file_uploader("🖼️ Upload Image", type=["jpg", "jpeg", "png"])
            uploaded_file = st.file_uploader("📁 Upload File", type=["pdf", "txt", "docx"])
            enable_cam = st.checkbox("📸 Enable Camera Permission")
            camera_image = None
            if enable_cam:
                camera_image = st.camera_input("Take a photo")
        with col2:
            web_search_enabled = st.checkbox("🌐 Enable Web Search")
            if st.button("⭐ Add Last Answer to Library"):
                if st.session_state.messages:
                    last_msg = st.session_state.messages[-1]["content"]
                    st.session_state.library.append(last_msg)
                    st.success("Saved to Library! 📚")
                else:
                    st.warning("No message to save.")
            audio_data = st.audio_input("🎙️ Voice Input (Record)")

    active_file = None
    display_img = None

    if uploaded_image:
        active_file = Image.open(uploaded_image)
        display_img = active_file
    elif camera_image:
        active_file = Image.open(camera_image)
        display_img = active_file
    elif uploaded_file:
        active_file = uploaded_file.read()
    elif audio_data:
        active_file = audio_data.read()

    prompt = st.chat_input("Type your message here...")

    if prompt or active_file or audio_data:
        user_text = prompt if prompt else "Analyze this attachment."
        if audio_data:
            user_text = "[Voice Input Audio Attached] " + user_text
        if web_search_enabled:
            user_text = f"[Web Search Active] {user_text}"

        st.session_state.messages.append(
            {"role": "user", "content": user_text, "image": display_img}
        )

        with st.chat_message("user"):
            st.markdown(user_text)
            if display_img:
                st.image(display_img, width=300)
            if audio_data:
                st.audio(audio_data)

        with st.chat_message("assistant"):
            with st.spinner("✨ AI is thinking..."):
                try:
                    if active_file and not audio_data:
                        response = chat.send_message([active_file, user_text])
                    elif audio_data:
                        response = chat.send_message([{"mime_type": "audio/wav", "data": active_file}, user_text])
                    else:
                        response = chat.send_message(user_text)

                    st.markdown(response.text)
                    st.session_state.messages.append(
                        {"role": "model", "content": response.text}
                    )
                    st.session_state.gemini_raw_history = chat.history
                except Exception as e:
                    st.error(f"Error: {e}")

    if st.session_state.library:
        with st.sidebar.expander("📚 Saved Library"):
            for idx, item in enumerate(st.session_state.library):
                st.write(f"{idx+1}. {item[:40]}...")

# ==================== TAB 2: IMAGE GENERATOR ====================
elif app_mode == "🎨 Image Generator":
    st.markdown("### 🎨 AI Image Studio")
    img_prompt = st.text_input("Enter image prompt (English):", key="img_prt")
    if st.button("Generate Image 🖼️", key="btn_img"):
        if img_prompt and credits >= 1:
            with st.spinner("Generating image..."):
                output = replicate.run(
                    "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
                    input={"prompt": img_prompt},
                )
                st.session_state["generated_img"] = get_image_bytes(output)
                deduct_credits(user_email, 1)
                st.rerun()

    if st.session_state.get("generated_img"):
        st.image(st.session_state["generated_img"], use_container_width=True)

# ==================== TAB 3: VIDEO GENERATOR ====================
elif app_mode == "🎥 Video Generator":
    st.markdown("### 🎥 AI Video Studio")
    video_prompt = st.text_input("Enter video prompt (English):", key="vid_prt")
    if st.button("Generate Video 🎬", key="btn_vid"):
        if video_prompt and credits >= 5:
            with st.spinner("Generating video... (Takes 1-2 mins)"):
                output = replicate.run(
                    "anotherjesse/zeroscope-v2-xl:9f747673945c62801b13b84701c783929c0ee784e4748ec062204894dda1a351",
                    input={"prompt": video_prompt},
                )
                st.video(get_image_bytes(output))
                deduct_credits(user_email, 5)

# ==================== TAB 4: SETTINGS & UPGRADE ====================
elif app_mode == "⚙️ Settings & Upgrade":
    st.markdown("### ⚙️ Settings & Credit Upgrade")

    st.subheader("🔍 Page Zoom Settings")
    zoom_level = st.slider("Adjust Page Zoom (%)", 75, 150, 100, 5)
    st.session_state["zoom_level"] = zoom_level
    if st.button("Apply Zoom"):
        st.rerun()

    st.markdown("---")
    st.subheader("🚀 Upgrade Credits (Scan & Pay)")
    st.write("Scan the UPI QR code below to add credits to your account:")

    col1, col2 = st.columns(2)
    with col1:
        st.image(generate_upi_qr(), width=200, caption="Scan with any UPI App")
    with col2:
        st.info("UPI ID for Payment:")
        st.code("shoukathali.kalathingalpalliyali@federal", language=None)
        st.success("After payment, contact admin or automated verification will update your credits.")

    st.markdown("---")
    st.subheader("📢 App Updates")
    st.info("Current Version: v1.2.1 (Stable)\n- Added Voice, Camera, File Uploads\n- Fixed Mobile Chat Input UI\n- Added Zoom & UPI Upgrade System")
