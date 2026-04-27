import streamlit as st
from openai import OpenAI
import os

# ==========================================
# 1. 页面基础配置
# ==========================================
st.set_page_config(
    page_title="物理智能教育空间",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 自定义 CSS 美化界面
st.markdown("""
    <style>
    .main { background-color: #f5f7f9; }
    .stChatMessage { border-radius: 15px; margin-bottom: 10px; }
    /* 确保公式有足够的行间距 */
    .katex-display { margin: 1em 0; }
    </style>
    """, unsafe_allow_html=True)


# ==========================================
# 2. 核心后端类
# ==========================================
class DeepSeekAssistant:
    def __init__(self, name, system_message, model="deepseek-chat"):
        self.name = name
        self.system_message = system_message
        self.model = model
        self.client = OpenAI(
            api_key="xx-xxxxxxxxxxxxxxxxxxxxxxxx", #输入自己的密钥
            base_url="https://api.deepseek.com"
        )

    def run_stream(self, messages, context_docs=""):
        full_system = self.system_message
        if context_docs:
            full_system += f"\n\n【重点：本地知识库内容】:\n{context_docs}\n"
            full_system += "\n注意：如果回答参考了上述知识库，请务必在回复第一行加上 [来源：本地知识库]；否则请加上 [来源：通用物理原理]。"

        full_messages = [{"role": "system", "content": full_system}] + messages

        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=full_messages,
                temperature=0.7,
                stream=True
            )
            return stream
        except Exception as e:
            st.error(f"⚠️ 链路异常 ({self.name}): {str(e)}")
            return None


# ==========================================
# 3. 初始化会话状态
# ==========================================
if "messages" not in st.session_state:
    st.session_state.messages = []
if "raw_knowledge" not in st.session_state:
    st.session_state.raw_knowledge = ""

# ==========================================
# 4. 侧边栏
# ==========================================
with st.sidebar:
    st.title("⚙️ 控制面板")
    st.subheader("📚 知识库加载")

    default_path = "/home/workingplace/qwen/ref1.txt"
    if os.path.exists(default_path) and not st.session_state.raw_knowledge:
        if st.button("加载默认知识库 (ref1.txt)"):
            with open(default_path, 'r', encoding='utf-8') as f:
                st.session_state.raw_knowledge = f.read()
            st.success("✅ 已加载默认路径资料")

    uploaded_file = st.file_uploader("或者上传新的 .txt 资料", type=["txt"])
    if uploaded_file:
        st.session_state.raw_knowledge = uploaded_file.read().decode("utf-8")
        st.success("✅ 新资料上传成功")

    if st.button("🗑️ 清空对话记录"):
        st.session_state.messages = []
        st.rerun()

# ==========================================
# 5. 主界面
# ==========================================
st.title("👨‍🏫 物理智能教育空间")
st.info("本系统采用 DeepSeek-R1 强逻辑模型，支持 LaTeX 公式实时渲染与本地教材溯源。")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ==========================================
# 6. 交互逻辑
# ==========================================
user_input = st.chat_input("请输入你的物理问题")

if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)
# 步骤一：意图识别
    with st.spinner("正在分析问题意图..."):
        router_prompt = "你是一个物理教学路由员。判断问题类型：如果是计算题/求解题输出 [SOLVE]；如果是概念解释/理论题输出 [CONCEPT]。只需回答这一个标签，不要有任何多余文字。"


        router = DeepSeekAssistant("路由员", router_prompt, model="deepseek-chat")

        intent_res = router.client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": router_prompt},
                {"role": "user", "content": user_input}
            ],
            max_tokens=20,
            temperature=0.1
        )
        intent = intent_res.choices[0].message.content


    # C. 步骤二：专家深度推导 (Reasoner)
    with st.status("🔍 专家正在检索知识并进行逻辑推导...", expanded=True) as status:
        if "[CONCEPT]" in intent:
            expert_prompt = "你是一位中学物理教育专家。1.首行标注[来源]。2.分析本质。3.使用 LaTeX 公式表示物理量。"
            agent_model = "deepseek-reasoner"
        else:
            expert_prompt = (
                "你是一位中学物理解题专家。请严格按照以下格式进行解题推导：\n"
                "1. 首行标注[来源]。\n"
                "2. 解题过程必须包含四个固定部分：\n"
                "   - 【已知】：列出题目中给出的已知物理量及符号。\n"
                "   - 【求】：明确需要求解的物理量。\n"
                "   - 【解】：详细的公式推导和数值计算过程。\n"
                "   - 【答】：简短明确的最终结论。\n"
                "3. 所有公式必须使用 LaTeX。"
            )
            agent_model = "deepseek-reasoner"

        expert = DeepSeekAssistant("专家", expert_prompt, model=agent_model)
        draft_content = ""
        expert_stream = expert.run_stream(
            [{"role": "user", "content": user_input}],
            context_docs=st.session_state.raw_knowledge[:3000]
        )

        if expert_stream:
            for chunk in expert_stream:
                if chunk.choices[0].delta.content:
                    draft_content += chunk.choices[0].delta.content
        status.update(label="✅ 专家推导完成", state="complete")

    with st.chat_message("assistant"):

        # --- 新增修改点：提取并格式化问题类型标签 ---
        if "[CONCEPT]" in intent:
            type_badge = "> 🏷️ **问题类型：概念题**\n\n"
        else:
            type_badge = "> 🏷️ **问题类型：计算题**\n\n"

        # --- 关键修改点：强化 LaTeX 格式约束 ---
        teacher_prompt = (
            "你是一位严谨的物理老师。请整理专家草稿并严格遵守以下规则，不得有任何偏差，如果你在计算过程中漏写了一个单位，将会导致学生理解困难，请务必保持极致的严谨。：\n\n"
            "1. **格式规范**：如果为计算题必须保持“已知、求、解、答”的结构。独立公式用 $$...$$，行内公式用 $...$。\n"
            "2. **单位强制要求（最重要）**：\n"
            "   - 在【解】的过程中，**每一个**出现的数字后面必须紧跟对应的物理单位（如 kg, J, m/s 等）。\n"
            "   - 无论是初始代入公式、中间计算过程、还是最后的计算结果，**严禁出现纯数字**。\n"
            "   - 即使是在连续乘法中，每个乘数都必须带单位，例如：$Q = 2kg \times 4.2\times 10^3 J/(kg·°C) \times 80°C$。\n"
            "3. **内容组织**：根据来源信息（本地知识库或通用原理）选择合适的开头语。\n"
            "4. **版本**：以中学生鲁科版教材为主要，其他教材为辅。"
            "5. **纠错排版**：修正专家草稿中可能的 LaTeX 语法错误，确保渲染美观。"
        )
        teacher = DeepSeekAssistant("物理老师", teacher_prompt, model="deepseek-reasoner")

        response_placeholder = st.empty()

        # --- 新增修改点：将类型标签预先赋值给 final_answer ---
        final_answer = type_badge

        teacher_input = f"学生问题：{user_input}\n\n专家草稿：\n{draft_content}"
        teacher_stream = teacher.run_stream(
            st.session_state.messages[:-1] + [{"role": "user", "content": teacher_input}])

        if teacher_stream:
            for chunk in teacher_stream:
                if chunk.choices[0].delta.content:
                    final_answer += chunk.choices[0].delta.content
                    # 使用 markdown 渲染，Streamlit 会自动识别 $ 和 $$
                    response_placeholder.markdown(final_answer + "▌")

            # 移除流式输出结束时的光标
            response_placeholder.markdown(final_answer)

    # 将带有标签的完整回答存入历史记录
    st.session_state.messages.append({"role": "assistant", "content": final_answer})