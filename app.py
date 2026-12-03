import io
import os
import tempfile
import time
import google.generativeai as genai
from PIL import Image
import qrcode
import replicate
import requests
import streamlit as st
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
        /* സ്റ്റ്രീംലിറ്റ് ഡിഫോൾട്ട് ഫൂട്ടർ മാത്രം ഹൈഡ് ചെയ്യുന്നു */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}

        .kps-header {
            display: flex;
            align-items: center;
            padding: 10px 0px;
            border-bottom: 1px solid #30363d;
            margin-bottom: 20px;
        }
        .kps-logo {
            font-size: 24px;
            font-weight: bold;
            color: #4F8BF9;
            text-decoration: none;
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

# --- KPSPOINT Custom Header ---
st.markdown(
    """
    <div class="kps-header">
        <span class="kps-logo">🚀 KPSPOINT AI Studio</span>
    </div>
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
    model_name="gemini-3.5-flash-lite", system_instruction=SYSTEM_INSTRUCTION
)


# --- Helper Functions ---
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
    return None


def deduct_credits(email, amount):
  current_credits = get_user_credits(email)
  if current_credits is None:
    return 0
  new_credits = current_credits - amount
  supabase.table("subscriptions").update({"credits": new_credits}).eq(
      "email", email
  ).execute()
  return new_credits


# --- Session State for Email ---
if "user_email" not in st.session_state:
  st.session_state.user_email = ""

# --- Check Payment Return from Cashfree ---
query_params = st.query_params
if "order_id" in query_params and "email" in query_params:
  return_order_id = query_params["order_id"]
  return_email = query_params["email"]

  try:
    app_id = st.secrets["CASHFREE_APP_ID"]
    secret_key = st.secrets["CASHFREE_SECRET_KEY"]
    url_cf_verify = f"https://api.cashfree.com/pg/orders/{return_order_id}"

    headers = {
        "accept": "application/json",
        "x-client-id": app_id,
        "x-client-secret": secret_key,
        "x-api-version": "2023-08-01",
    }

    response = requests.get(url_cf_verify, headers=headers)
    if response.status_code == 200:
      order_data = response.json()
      if order_data.get("order_status") == "PAID":
        st.session_state.user_email = return_email
        paid_amount = float(order_data.get("order_amount", 100))
        added_credits = int(paid_amount / 10)  # ₹10 = 1 Credit

        current_credits = get_user_credits(return_email)
        if current_credits is not None:
          new_credits = current_credits + added_credits
          supabase.table("subscriptions").update({"credits": new_credits}).eq(
              "email", return_email
          ).execute()
          st.success(
              f"🎉 Payment Successful! {added_credits} Credits added to your"
              " account."
          )
          st.query_params.clear()
          st.rerun()
  except Exception as e:
    st.error(f"Payment verification error: {e}")


# --- Sidebar UI ---
with st.sidebar:
  st.subheader("🔐 Login / Sign Up")
  with st.form("login_form"):
    email_input = st.text_input(
        "Enter your email to start:", value=st.session_state.user_email
    )
    login_submitted = st.form_submit_button("Login 🚀")

    if login_submitted:
      cleaned_email = email_input.strip().lower()
      if cleaned_email and "@" in cleaned_email:
        st.session_state.user_email = cleaned_email
        st.rerun()
      else:
        st.warning("Please enter a valid email!")

  if st.session_state.user_email:
    user_email = st.session_state.user_email
    credits = get_user_credits(user_email)
    st.success(f"Logged in: {user_email}")
    if credits is not None:
      st.metric("💰 Your Credits", credits)

    st.markdown("---")
    st.subheader("💳 Recharge Credits (Cashfree)")
    st.write("**Rate:** ₹10 = 1 Credit (Minimum ₹100)")

    # Custom amount input for user
    custom_amount = st.number_input(
        "Enter amount in INR (Min ₹100):",
        min_value=100.0,
        step=10.0,
        value=100.0,
    )
    calculated_credits = int(custom_amount / 10)
    st.info(f"🎁 You will get: **{calculated_credits} Credits**")

    if st.button(f"Pay ₹{custom_amount} via Cashfree 🚀"):
      try:
        app_id = st.secrets["CASHFREE_APP_ID"]
        secret_key = st.secrets["CASHFREE_SECRET_KEY"]

        url_cf = "https://api.cashfree.com/pg/orders"

        headers = {
            "accept": "application/json",
            "content-type": "application/json",
            "x-client-id": app_id,
            "x-client-secret": secret_key,
            "x-api-version": "2023-08-01",
        }

        order_id = f"order_{int(time.time())}"
        app_url = "https://kpspoint-ai.streamlit.app"

        payload = {
            "order_id": order_id,
            "order_amount": float(custom_amount),
            "order_currency": "INR",
            "customer_details": {
                "customer_id": f"cust_{int(time.time())}",
                "customer_phone": "9999999999",
                "customer_name": user_email.split("@")[0],
                "customer_email": user_email,
            },
            "order_meta": {
                "return_url": (
                    f"{app_url}/?order_id={order_id}&email={user_email}"
                )
            },
        }

        response = requests.post(url_cf, json=payload, headers=headers)

        if response.status_code == 200 or response.status_code == 201:
          res_data = response.json()
          payment_link = res_data.get("payment_link") or res_data.get("link_url")

          if not payment_link:
            session_id = res_data.get("payment_session_id")
            if session_id:
              payment_link = f"https://payments.cashfree.com/order/#{session_id}"

          if payment_link:
            st.success("Payment Link Generated!")
            st.markdown(
                f"👉 <a href='{payment_link}' target='_blank'"
                f" style='color: #4F8BF9; font-size: 18px; font-weight:"
                f" bold;'>Click here to Pay ₹{custom_amount} 🚀</a>",
                unsafe_allow_html=True,
            )
          else:
            st.error("Payment link could not be generated!")
            st.json(res_data)
        else:
          st.error(f"Cashfree Error ({response.status_code}): {response.text}")

      except Exception as e:
        st.error(f"Connection Error: {e}")

    st.markdown("---")
    st.markdown("#### 🌍 International Users")
    st.link_button("Pay via PayPal 💵", "https://paypal.me/kpyard")

# --- Main App UI ---
current_user = st.session_state.user_email

if not current_user:
  st.markdown(
      "<h1 style='text-align: center; color: #4F8BF9;'>🚀 Welcome to KPSPOINT"
      " AI Studio</h1>",
      unsafe_allow_html=True,
  )
  st.markdown(
      "<h3 style='text-align: center; color: gray;'>Please enter your email"
      " in the sidebar to start.</h3>",
      unsafe_allow_html=True,
  )
  st.stop()

credits = get_user_credits(current_user)
if credits is None:
  st.stop()

if credits <= 0:
  st.error(
      "❌ You have 0 credits left! Please recharge from the sidebar to"
      " continue."
  )
  st.stop()

# --- Mode Selection ---
ai_mode = st.radio(
    "Choose Service:",
    [
        "💬 AI Chat & Voice",
        "🎨 Replicate Text-to-Image",
        "🎥 Replicate Image-to-Video",
    ],
    horizontal=True,
)

st.markdown("---")

# ==================== 1. AI CHAT & VOICE ====================
if ai_mode == "💬 AI Chat & Voice":
  st.title("🤖 AI Assistant & Voice Chat")
  st.info(
      "ℹ️ Note: 1 Credit will be deducted for every 10 chats. You can also"
      " upload images or files below."
  )

  # ഫയലുകൾ അല്ലെങ്കിൽ ചിത്രങ്ങൾ അപ്‌ലോഡ് ചെയ്യാനുള്ള സൗകര്യം
  uploaded_file = st.file_uploader(
      "ചിത്രമോ ഫയലോ അപ്‌ലോഡ് ചെയ്യുക (ഓപ്ഷണൽ):",
      type=["png", "jpg", "jpeg", "pdf", "txt"],
  )

  if "messages" not in st.session_state:
    st.session_state.messages = []

  if "chat_session" not in st.session_state:
    st.session_state.chat_session = model.start_chat(history=[])

  for message in st.session_state.messages:
    with st.chat_message(message["role"]):
      if message["role"] == "user" and message.get("is_audio"):
        st.audio(message["content"])
      elif message.get("is_image"):
        st.image(message["content"], width=300)
        st.markdown(message["text"])
      else:
        st.markdown(message["content"])

  prompt = st.chat_input("Ask AI anything...")

  if prompt or uploaded_file:
    if credits < 0.1:
      st.error("❌ Not enough credits for chat!")
    else:
      user_message = prompt if prompt else "ഈ ഫയലിനെക്കുറിച്ച് വിവരിക്കുക:"

      # ചിത്രം അപ്‌ലോഡ് ചെയ്തിട്ടുണ്ടെങ്കിൽ
      if uploaded_file is not None and uploaded_file.type.startswith("image/"):
        image = Image.open(uploaded_file)

        st.session_state.messages.append({
            "role": "user",
            "is_image": True,
            "content": image,
            "text": user_message,
        })

        with st.chat_message("user"):
          st.image(image, width=300)
          st.markdown(user_message)

        with st.chat_message("assistant"):
          with st.spinner("⏳ AI is analyzing the image..."):
            try:
              response = model.generate_content([image, user_message])
              st.markdown(response.text)
              st.session_state.messages.append({
                  "role": "assistant",
                  "content": response.text,
              })
              deduct_credits(current_user, 0.1)
            except Exception as e:
              st.error(f"Error: {e}")

      # സാധാരണ ടെക്സ്റ്റ് ചാറ്റ് മാത്രം ആണെങ്കിൽ
      else:
        st.session_state.messages.append(
            {"role": "user", "content": user_message}
        )
        with st.chat_message("user"):
          st.markdown(user_message)

        with st.chat_message("assistant"):
          with st.spinner("⏳ AI is thinking..."):
            try:
              response = st.session_state.chat_session.send_message(
                  user_message
              )
              st.markdown(response.text)
              st.session_state.messages.append({
                  "role": "assistant",
                  "content": response.text,
              })
              deduct_credits(current_user, 0.1)
            except Exception as e:
              st.error(f"Error: {e}")

# ==================== 2. REPLICATE TEXT-TO-IMAGE ====================
elif ai_mode == "🎨 Replicate Text-to-Image":
  st.title("🎨 Replicate Text-to-Image Generator")
  st.write("Generate high-quality images using advanced models")

  image_model_choice = st.selectbox(
      "Select Image Model & Quality:",
      (
          "⚡ FLUX Schnell (1 Credit - ₹10)",
          "🔥 FLUX 1.1 Pro (1 Credit - ₹10)",
          "🎨 Ideogram v3 Quality (2 Credits - ₹20)",
      ),
  )

  img_prompt = st.text_input(
      "Enter image prompt:", placeholder="e.g., Cyberpunk futuristic city"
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

  st.write(f"💰 **Cost:** {image_cost} Credit(s)")

  if st.button("Generate Image 🖼️", key="btn_gen_img"):
    if not img_prompt.strip():
      st.warning("Please enter a prompt!")
    elif credits < image_cost:
      st.error(f"❌ You need at least {image_cost} credit(s)!")
    else:
      with st.spinner("⏳ Generating image..."):
        try:
          output = replicate.run(
              model_id,
              input={"prompt": img_prompt.strip()},
          )
          image_url = str(output[0]) if isinstance(output, list) else str(output)

          st.image(image_url, caption="Generated Image")
          deduct_credits(current_user, image_cost)
          st.success(f"✅ Image generated & {image_cost} credit(s) deducted!")
        except Exception as e:
          st.error(f"Error: {e}")

# ==================== 3. REPLICATE IMAGE-TO-VIDEO ====================
elif ai_mode == "🎥 Replicate Image-to-Video":
  st.title("🎥 Replicate Image-to-Video Generator")
  st.write("Generate cinematic videos using MiniMax AI Models")

  # MiniMax വീഡിയോ മോഡലുകൾ തിരഞ്ഞെടുക്കാനുള്ള സെലക്ഷൻ
  video_model_choice = st.selectbox(
      "Select MiniMax Video Model:",
      (
          "🚀 MiniMax H3 Highspeed",
          "⚡ MiniMax H3 Lite",
          "🎬 MiniMax Video-01 (Hailuo)",
          "🎥 Hailuo 2.3",
      ),
  )

  if "H3 Highspeed" in video_model_choice:
    video_model_id = "minimax/h3-highspeed"
  elif "H3 Lite" in video_model_choice:
    video_model_id = "minimax/h3-lite"
  elif "Video-01" in video_model_choice:
    video_model_id = "minimax/video-01"
  else:
    video_model_id = "minimax/hailuo-2.3"

  video_duration = st.slider(
      "Select Video Duration (Seconds):", min_value=5, max_value=60, value=5
  )
  required_credits = video_duration * 3

  st.write(
      f"💰 **Total Cost:** {required_credits} Credits (₹{required_credits * 10})"
  )

  uploaded_image = st.file_uploader(
      "Upload Source Image:", type=["jpg", "jpeg", "png"]
  )
  if uploaded_image is not None:
    st.image(uploaded_image, caption="Uploaded Image", width=300)

  video_prompt = st.text_input(
      "Enter video prompt/instructions:",
      placeholder="e.g., Cinematic camera movement, high quality...",
  )

  if st.button("Generate Video 🎬", key="btn_i2v"):
    if uploaded_image is None:
      st.warning("Please upload an image first!")
    elif not video_prompt.strip():
      st.warning("Please enter a prompt!")
    elif credits < required_credits:
      st.error(f"❌ You need at least {required_credits} credits!")
    else:
      with st.spinner(
          f"⏳ Generating video via {video_model_choice}... Please wait..."
      ):
        try:
          with tempfile.NamedTemporaryFile(
              delete=False, suffix=".jpg"
          ) as tmp_file:
            tmp_file.write(uploaded_image.getvalue())
            tmp_file_path = tmp_file.name

          with open(tmp_file_path, "rb") as image_file:
            inputs = {
                "prompt": video_prompt.strip(),
                "first_frame_image": image_file,
                "prompt_optimizer": True,
            }

            output = replicate.run(video_model_id, input=inputs)

          os.unlink(tmp_file_path)

          video_url = str(output[0]) if isinstance(output, list) else str(output)

          st.video(video_url)
          deduct_credits(current_user, required_credits)
          st.success(
              f"✅ Video generated & {required_credits} credits deducted!"
          )
        except Exception as e:
          st.error(f"Error: {e}")
