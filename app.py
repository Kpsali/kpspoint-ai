import io
import os
import tempfile
import time
import fal_client
import google.generativeai as genai
from PIL import Image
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
os.environ["FAL_KEY"] = st.secrets[
    "FAL_KEY"
]  # <--- fal.ai API Key added here

# --- Supabase Configuration ---
url: str = st.secrets["SUPABASE_URL"]
key: str = st.secrets["SUPABASE_KEY"]
supabase: Client = create_client(url, key)

# --- SYSTEM INSTRUCTION FOR MULTILINGUAL SUPPORT ---
SYSTEM_INSTRUCTION = """
You are the AI assistant for KPSPOINT AI Studio. 
Rules:
1. Reply in the same language or script that the user uses to ask the question (e.g., if asked in Malayalam, reply in Malayalam; if asked in English, reply in English; if asked in Manglish, reply accordingly).
2. Be helpful, precise, and polite.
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
      return int(response.data[0]["credits"])
    else:
      supabase.table("subscriptions").insert(
          {"email": email, "credits": 100}
      ).execute()
      return 100
  except Exception as e:
    st.error(f"Database Error: {e}")
    return None


def deduct_credits(email, amount):
  current_credits = get_user_credits(email)
  if current_credits is None:
    return 0
  new_credits = int(current_credits - int(amount))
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
        raw_amount = order_data.get("order_amount", 100)
        paid_amount = float(raw_amount) if raw_amount else 100.0
        added_credits = int(paid_amount)  # ₹1 = 1 Credit

        current_credits = get_user_credits(return_email)
        if current_credits is not None:
          new_credits = int(current_credits) + added_credits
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
    st.write(
        "**Rate:** ₹1 = 1 Credit (Minimum ₹100)\n*Supports UPI, Cards, Net"
        " Banking & International Cards*"
    )

    custom_amount = st.number_input(
        "Enter amount in INR (Min ₹100):",
        min_value=100.0,
        step=10.0,
        value=100.0,
    )
    calculated_credits = int(custom_amount)
    st.info(f"🎁 You will get: **{calculated_credits} Credits**")

    if st.button(f"Pay ₹{custom_amount} via All UPI,Cards,Net Bank 🚀"):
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

        if response.status_code in [200, 201]:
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
                f" bold;'>Click here to Pay ₹{custom_amount} via UPI / Cards / Net Banking 🚀</a>",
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

    if st.button("Sign Out 🚪"):
      st.session_state.user_email = ""
      st.session_state.messages = []
      if "chat_session" in st.session_state:
        del st.session_state.chat_session
      st.rerun()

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
        "🚀 fal.ai Image Studio",
        "🎥 MiniMax / Hailuo Video Studio",
    ],
    horizontal=True,
)

st.markdown("---")

# ==================== 1. AI CHAT & VOICE ====================
if ai_mode == "💬 AI Chat & Voice":
  st.title("🤖 AI Assistant & Voice Chat")
  st.info("ℹ️ Note: 1 Credit will be deducted for every chat.")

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

  prompt = st.chat_input("Ask AI anything...")
  if prompt:
    if credits < 1:
      st.error("❌ Not enough credits for chat!")
    else:
      st.session_state.messages.append(
          {"role": "user", "content": prompt, "is_audio": False}
      )
      with st.chat_message("user"):
        st.markdown(prompt)

      with st.chat_message("assistant"):
        with st.spinner("⏳ AI is thinking..."):
          try:
            response = st.session_state.chat_session.send_message(prompt)
            st.markdown(response.text)
            st.session_state.messages.append({
                "role": "assistant",
                "content": response.text,
                "is_audio": False,
            })
            deduct_credits(current_user, 1)
          except Exception as e:
            st.error(f"Error: {e}")

# ==================== 2. REPLICATE TEXT-TO-IMAGE ====================
elif ai_mode == "🎨 Replicate Text-to-Image":
  st.title("🎨 Replicate Text-to-Image Generator")
  st.write("Generate high-quality images using advanced models")

  image_model_choice = st.selectbox(
      "Select Image Model & Quality:",
      (
          "⚡ FLUX Schnell (10 Credits - ₹10)",
          "🔥 FLUX 1.1 Pro (10 Credits - ₹10)",
          "🎨 Ideogram v3 Quality (20 Credits - ₹20)",
          "🖼️ MiniMax Image-01 (2 Credits - ₹2)",
      ),
  )

  img_prompt = st.text_input(
      "Enter image prompt:", placeholder="e.g., Cyberpunk futuristic city"
  )

  if "Schnell" in image_model_choice:
    model_id = "black-forest-labs/flux-schnell"
    image_cost = 10
  elif "Pro" in image_model_choice:
    model_id = "black-forest-labs/flux-1.1-pro"
    image_cost = 10
  elif "Ideogram" in image_model_choice:
    model_id = "ideogram-ai/ideogram-v3-quality"
    image_cost = 20
  else:
    model_id = "minimax/image-01"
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

# ==================== 3. fal.ai IMAGE STUDIO ====================
elif ai_mode == "🚀 fal.ai Image Studio":
  st.title("🚀 fal.ai Fast Image Generator")
  st.write("Generate stunning images instantly using fal.ai models (Flux)")

  fal_model_choice = st.selectbox(
      "Select fal.ai Model:",
      (
          "⚡ FLUX.1 Schnell (5 Credits - ₹5)",
          "🔥 FLUX.1 Dev (10 Credits - ₹10)",
      ),
  )

  fal_prompt = st.text_input(
      "Enter prompt for fal.ai:",
      placeholder="e.g., A futuristic cyberpunk city in neon lights",
  )

  if "Schnell" in fal_model_choice:
    fal_model_id = "fal-ai/flux/schnell"
    fal_cost = 5
  else:
    fal_model_id = "fal-ai/flux/dev"
    fal_cost = 10

  st.write(f"💰 **Cost:** {fal_cost} Credit(s)")

  if st.button("Generate via fal.ai 🎨", key="btn_fal_gen"):
    if not fal_prompt.strip():
      st.warning("Please enter a prompt!")
    elif credits < fal_cost:
      st.error(
          f"❌ You need at least {fal_cost} credit(s)! Your balance is {credits}"
          " credits."
      )
    else:
      with st.spinner("⏳ Generating image via fal.ai... Please wait..."):
        try:
          handler = fal_client.submit(
              fal_model_id,
              arguments={"prompt": fal_prompt.strip()},
          )
          result = handler.get()
          image_url = result["images"][0]["url"]

          st.image(image_url, caption="Generated by fal.ai")
          deduct_credits(current_user, fal_cost)
          st.success(
              f"✅ Image generated successfully & {fal_cost} credit(s) deducted!"
          )

        except Exception as e:
          st.error(f"fal.ai API Error: {e}")

# ==================== 4. MINIMAX / HAILUO VIDEO STUDIO ====================
elif ai_mode == "🎥 MiniMax / Hailuo Video Studio":
  st.title("🎥 MiniMax & Hailuo Video Studio")
  st.write(
      "Generate cinematic videos with advanced models and precise pricing."
  )

  pricing_data = {
      "MiniMax H3-Lite (480P)": {
          "ref": "minimax/h3-lite",
          "type": "video",
          "rate": 4.00,
          "resolution": "480P",
      },
      "MiniMax H3-Lite (768P)": {
          "ref": "minimax/h3-lite",
          "type": "video",
          "rate": 3.60,
          "resolution": "768P",
      },
      "MiniMax H3-Highspeed (768P)": {
          "ref": "minimax/h3-highspeed",
          "type": "video",
          "rate": 5.50,
          "resolution": "768P",
      },
      "MiniMax H3 (768P)": {
          "ref": "minimax/h3",
          "type": "video",
          "rate": 12.00,
          "resolution": "768P",
      },
      "MiniMax 2K Output": {
          "ref": "minimax/video-01",
          "type": "video",
          "rate": 20.00,
          "resolution": "2K",
      },
      "Hailuo-2.3-Fast (768P - Option 1)": {
          "ref": "minimax/hailuo-2.3-fast",
          "type": "video",
          "rate": 6.25,
          "resolution": "768P",
      },
      "Hailuo-2.3-Fast (768P - Option 2)": {
          "ref": "minimax/hailuo-2.3-fast",
          "type": "video",
          "rate": 10.40,
          "resolution": "768P",
      },
      "Hailuo-2.3-Fast (1080P)": {
          "ref": "minimax/hailuo-2.3-fast",
          "type": "video",
          "rate": 6.45,
          "resolution": "1080P",
      },
      "Hailuo-2.3 (768P - Option 1)": {
          "ref": "minimax/hailuo-2.3",
          "type": "video",
          "rate": 6.35,
          "resolution": "768P",
      },
      "Hailuo-2.3 (768P - Option 2)": {
          "ref": "minimax/hailuo-2.3",
          "type": "video",
          "rate": 10.62,
          "resolution": "768P",
      },
      "Hailuo-2.3 (1080P)": {
          "ref": "minimax/hailuo-2.3",
          "type": "video",
          "rate": 6.55,
          "resolution": "1080P",
      },
      "Hailuo-02-Fast (512P - Option 1)": {
          "ref": "minimax/hailuo-02-fast",
          "type": "video",
          "rate": 6.15,
          "resolution": "512P",
      },
      "Hailuo-02-Fast (512P - Option 2)": {
          "ref": "minimax/hailuo-02-fast",
          "type": "video",
          "rate": 10.21,
          "resolution": "512P",
      },
      "Hailuo-02 (512P - Option 1)": {
          "ref": "minimax/hailuo-02",
          "type": "video",
          "rate": 6.16,
          "resolution": "512P",
      },
      "Hailuo-02 (512P - Option 2)": {
          "ref": "minimax/hailuo-02",
          "type": "video",
          "rate": 10.21,
          "resolution": "512P",
      },
      "Hailuo-02 (768P - Option 1)": {
          "ref": "minimax/hailuo-02",
          "type": "video",
          "rate": 6.33,
          "resolution": "768P",
      },
      "Hailuo-02 (768P - Option 2)": {
          "ref": "minimax/hailuo-02",
          "type": "video",
          "rate": 10.53,
          "resolution": "768P",
      },
      "Hailuo-02 (1080P)": {
          "ref": "minimax/hailuo-02",
          "type": "video",
          "rate": 6.57,
          "resolution": "1080P",
      },
      "MiniMax Video-01-Director (Fixed)": {
          "ref": "minimax/video-01-director",
          "type": "fixed",
          "rate": 58.00,
          "resolution": "Standard",
      },
      "MiniMax Video-01-Live (Fixed)": {
          "ref": "minimax/video-01-live",
          "type": "fixed",
          "rate": 58.00,
          "resolution": "Standard",
      },
      "MiniMax Video-01 T2V (Fixed)": {
          "ref": "minimax/video-01",
          "type": "fixed",
          "rate": 58.00,
          "resolution": "T2V",
      },
      "MiniMax Video-01 S2V (Fixed)": {
          "ref": "minimax/video-01",
          "type": "fixed",
          "rate": 58.00,
          "resolution": "S2V",
      },
  }

  selected_model = st.selectbox(
      "Select AI Model & Resolution:", list(pricing_data.keys())
  )
  model_info = pricing_data[selected_model]

  st.info(
      f"ℹ️ Model: `{selected_model}` | Resolution:"
      f" **{model_info['resolution']}** | Rate: ₹{model_info['rate']}"
  )

  uploaded_image = st.file_uploader(
      "Upload Source Image (Optional for S2V/Image-to-Video):",
      type=["jpg", "jpeg", "png"],
  )
  if uploaded_image is not None:
    st.image(uploaded_image, caption="Uploaded Source Image", width=300)

  video_prompt = st.text_area(
      "Enter video prompt/instructions:",
      placeholder="e.g., Cinematic camera movement, high quality...",
  )

  total_cost = 0
  duration = 5
  count = 1

  if model_info["type"] == "video":
    st.write(f"💰 **Rate:** ₹{model_info['rate']} per second of output video")
    duration = int(
        st.number_input(
            "Select Video Duration (Seconds):",
            min_value=1,
            max_value=60,
            value=5,
            step=1,
        )
    )
    total_cost = int(duration * model_info["rate"])

  elif model_info["type"] == "fixed":
    st.write(f"💰 **Rate:** Fixed ₹{model_info['rate']} per output video")
    count = int(
        st.number_input(
            "Select Number of Outputs:",
            min_value=1,
            max_value=10,
            value=1,
            step=1,
        )
    )
    total_cost = int(count * model_info["rate"])

  st.markdown("---")
  st.subheader(f"💳 Total Cost: ₹{total_cost} Credits")

  if st.button("Generate Video 🎬", key="btn_video_gen"):
    if not video_prompt.strip():
      st.warning("Please enter a prompt!")
    elif credits < total_cost:
      st.error(
          f"❌ You need at least {total_cost} credits! Your current balance is"
          f" {credits} credits."
      )
    else:
      with st.spinner(
          "⏳ Generating video via Replicate API... Please wait..."
      ):
        try:
          inputs = {
              "prompt": video_prompt.strip(),
              "prompt_optimizer": True,
          }

          if model_info["type"] == "video":
            inputs["duration"] = int(duration)
            inputs["resolution"] = model_info["resolution"]

          if uploaded_image is not None:
            with tempfile.NamedTemporaryFile(
                delete=False, suffix=".jpg"
            ) as tmp_file:
              tmp_file.write(uploaded_image.getvalue())
              tmp_file_path = tmp_file.name

            with open(tmp_file_path, "rb") as image_file:
              inputs["first_frame_image"] = image_file
              output = replicate.run(model_info["ref"], input=inputs)
            os.unlink(tmp_file_path)
          else:
            output = replicate.run(model_info["ref"], input=inputs)

          deduct_credits(current_user, total_cost)

          video_url = str(output[0]) if isinstance(output, list) else str(output)
          st.video(video_url)
          st.success(
              f"✅ Video generated & {total_cost} credits deducted successfully!"
          )

        except Exception as e:
          st.error(f"Replicate API Error: {e}")
