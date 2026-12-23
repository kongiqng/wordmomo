# 🎧 WordMomo · AI 智能陪伴 + 情景电台音乐播放器

基于 **Streamlit + OpenAI 兼容接口（OpenAI / DeepSeek）+ SQLite** 的网页应用：

- 🔐 **邮箱验证码登录 / 退出**：首次登录自动注册；验证码存数据库（哈希 + 5 分钟有效期 + 60 秒冷却 + 最多尝试 5 次）；用户数据全部落库
- 🎬 **情景电台**：6 个情景（深夜电台 / 专注自习 / 清晨唤醒 / 治愈时刻 / 活力充电 / 睡前哄睡）一键切换 —— 自动播放对应情绪的人声歌曲，AI 聊天语气与快捷话题同步变化
- 🎵 **一体化歌单播放器**：播放列表抽屉、上一首 / 下一首、随机播放、循环三态（列表 / 单曲 / 顺序）、睡眠定时（15 / 30 / 60 分钟倒计时自动暂停）、进度与音量、沉浸歌词、均衡器动画、主题色随歌曲切换、键盘快捷键（空格 / ←→ / Esc）
- 🎼 **歌词体验**：LRC 逐句高亮同步滚动，点击歌词跳转进度；无时间轴的纯文本歌词也能优雅展示
- 💬 **AI 智能陪伴**：流式回复、可配置人设（名字 / 性格 / 回复风格），聊天记录按用户持久化在 SQLite；当前情景的语气会自动注入对话
- 🔊 **AI 人声回复（可开关）**：侧边栏一键开启后，AI 的每条新回复会用浏览器内置语音（Web Speech API）朗读出来 —— 无需额外 API Key 或第三方服务；自动挑选中文语音、清洗 Markdown / emoji，rerun 不重复朗读
- 🗣 **声音偏好与语速**：开启人声回复后可选音色（自动 / 温柔女声 / 活泼女声 / 沉稳男声 / 英文）与语速（0.7~1.5 倍），按账号保存
- 🎙 **我的音色（录音克隆）**：照着朗读稿录 8~10 秒，调用硅基流动 CosyVoice2 复刻你的音色，AI 回复就能用「你的声音」朗读（支持播放 / 暂停 / 重听）；需要 `SILICONFLOW_API_KEY`（也可在侧边栏临时填入，仅本次会话有效）
- 🎤 **语音输入**：聊天框上方点「🎤 语音输入」对着麦克风说话，浏览器自动识别成文字填入聊天输入框（Chrome / Edge 支持，可勾选「自动发送」）
- 🎧 **AI 推歌**：根据最近的聊天情绪，让 AI 从曲库挑一首歌并给出推荐理由，同步切换情景
- 🎤 **7 首内置歌手演唱歌曲**：全部为开放授权（CC BY / CC BY-SA / CC0）的正版人声作品，来自 Wikimedia Commons，应用内「🎼 音乐版权与署名」面板与下方表格均保留署名
- 🌐 **在线搜歌**：从 Wikimedia Commons 开放授权曲库搜索歌曲 / 器乐 / 朗读并直接在线播放（无版权风险）；支持「✨ AI 帮我找」（根据当前情景与聊天内容自动生成关键词）；结果下方提供网易云音乐 / QQ 音乐官方搜索跳转链接
- 📤 **曲库管理**：支持上传 mp3 / wav / ogg / m4a / flac 与 .lrc 歌词（同名自动配对）、收藏、播放任意曲目、删除自己上传的歌曲

## 目录结构

```
app.py                      # Streamlit 主程序（登录页 / 情景电台 / 聊天 / 音乐馆）
modules/
  config.py                 # 路径、Secrets / 环境变量读取
  db.py                     # SQLite：users / login_codes / chat_messages / user_settings / songs / favorites
  auth.py                   # 验证码登录、退出、会话管理
  mailer.py                 # SMTP 发送验证码邮件
  ai.py                     # OpenAI 兼容接口：陪伴聊天流式回复（含情景语气）+ AI 推歌
  music.py                  # 内置歌曲清单、上传处理、LRC 读取、歌单播放器 HTML 构建
  websearch.py              # 在线搜歌：从 Wikimedia Commons 检索开放授权音频
  voice.py                  # 语音组件：AI 人声回复 / 麦克风语音输入 / 克隆音色播放条（HTML 模板）
  speech.py                 # 硅基流动语音服务：CosyVoice2 语音合成与录音克隆「我的音色」
  player_template.py        # 歌单播放器 HTML/CSS/JS 模板（播放列表 / 歌词同步 / 定时等）
static/builtin/             # 内置 7 首开放授权人声歌曲（mp3）与 4 份歌词（.lrc），随仓库分发
static/music/               # 用户上传的音乐与 .lrc 歌词（运行时自动创建，不入库）
.streamlit/config.toml      # 开启静态资源服务（音频通过 /app/static/... 访问）与主题
.streamlit/secrets.toml.example  # 密钥配置示例
storage/app.db              # SQLite 数据库（运行时自动创建，不入库）
requirements.txt / Dockerfile
```

## 一、本地运行

```powershell
# 1. 安装依赖（已安装 streamlit / openai 可跳过）
D:\App\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. 配置密钥（二选一）
#    A. 复制 .streamlit/secrets.toml.example 为 .streamlit/secrets.toml 并填写
#    B. 或者设置环境变量：
#       $env:AI_API_KEY="sk-xxx"; $env:AI_BASE_URL="https://api.deepseek.com"; $env:AI_MODEL="deepseek-chat"

# 3. 启动（在 D:\App 目录下执行；开启静态资源服务以便播放器加载音频）
D:\App\.venv\Scripts\python.exe -m streamlit run app.py --server.enableStaticServing true
```

打开浏览器访问 `http://localhost:8501` 即可（若 8501 被占用，追加 `--server.port 8511`）。

- 未配置 SMTP 时，登录页自动进入**演示模式**：验证码直接显示在页面上并自动填入，方便本地体验；配置 SMTP 后改为邮箱发送。
- 未配置 AI Key 时，聊天会提示未配置，情景电台与音乐播放不受影响。

### 密钥配置项（`.streamlit/secrets.toml` 或环境变量均可）

| 配置项 | 说明 |
| --- | --- |
| `AI_API_KEY` | AI 接口密钥（也兼容 `OPENAI_API_KEY` / `DEEPSEEK_API_KEY`） |
| `AI_BASE_URL` | 接口地址：DeepSeek 填 `https://api.deepseek.com`，OpenAI 填 `https://api.openai.com/v1` |
| `AI_MODEL` | 模型名，如 `deepseek-chat`、`gpt-4o-mini` |
| `SMTP_HOST` / `SMTP_PORT` | 邮箱 SMTP 服务器，如 QQ 邮箱 `smtp.qq.com` / `465` |
| `SMTP_USER` / `SMTP_PASSWORD` | 发件邮箱与 **SMTP 授权码**（不是登录密码） |
| `SMTP_SSL` | 465 端口填 `true`；587 端口填 `false`（自动 STARTTLS） |
| `SILICONFLOW_API_KEY` | 硅基流动 API Key（可选）：用于「我的音色」录音克隆与语音合成；不配置也可在侧边栏临时填入（仅本次会话有效，不落盘） |

## 二、发布到网上

### 方式 A：Streamlit Community Cloud（免费，最简单）

1. 把本项目推到 GitHub 仓库（`.gitignore` 已排除 `secrets.toml`、`storage/`、`static/music/`；`static/builtin/` 内置歌曲随仓库发布）。
2. 打开 <https://share.streamlit.io> → **Create app** → 选择仓库，入口文件填 `app.py`。
3. 在 **Advanced settings → Secrets** 粘贴 `.streamlit/secrets.toml.example` 的内容并换成真实值。
4. Deploy，几十秒后即可获得公网地址 `https://xxx.streamlit.app`。

> 注意：Community Cloud 的文件系统是临时的，重启会丢失 SQLite 数据和用户上传的音乐（内置 7 首歌曲会随仓库自动就位，验证码演示模式也能登录）。要长期保存用户数据请用方式 B 挂载持久化磁盘。

### 方式 B：Docker / Render / Railway / 云服务器（可持久化数据）

```bash
docker build -t wordmomo-ai .
docker run -d -p 8501:8501 \
  -e AI_API_KEY=sk-xxx -e AI_BASE_URL=https://api.deepseek.com -e AI_MODEL=deepseek-chat \
  -e SMTP_HOST=smtp.qq.com -e SMTP_PORT=465 -e SMTP_USER=xxx@qq.com -e SMTP_PASSWORD=授权码 \
  -v wordmomo_storage:/app/storage -v wordmomo_music:/app/static/music \
  --name wordmomo wordmomo-ai
```

- 在 Render 等平台部署时：Runtime 选 Docker，挂载持久化磁盘到 `/app/storage` 和 `/app/static/music`，环境变量填上面的密钥。
- 自己的服务器 + Nginx：反向代理到 `127.0.0.1:8501`，并开启 WebSocket 升级（Streamlit 依赖 websocket）：

```nginx
location / {
    proxy_pass http://127.0.0.1:8501;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 86400;
}
```

## 三、使用说明

1. 输入邮箱点「📮 发送验证码」，再输入 6 位验证码点「🔓 登录 / 注册」（首次自动建号）。
2. 左侧：顶部显示当前情景的问候卡片；点击快捷话题可一键发送，或直接输入和 AI 聊天；输入框上方有「🎤 语音输入」条，点一下对着麦克风说话，识别结果会自动填进聊天输入框（可勾选「自动发送」）。侧边栏可修改人设、打开「🔊 AI 人声回复」开关（开启后可选择声音偏好与语速；想用自己录音的音色，在「🎙 我的音色 · 录音克隆」里照着朗读稿录 8~10 秒并点「✨ 创建我的音色」，需要硅基流动 API Key）、清空聊天记录、退出登录。
3. 右侧：顶部「🎬 情景电台」切换情景，会自动播放对应情绪的歌曲并切换 AI 聊天语气；下方歌单播放器内可点 ☰ 打开播放列表、切换歌曲、随机 / 循环、设置睡眠定时、开启 📖 沉浸歌词；空格暂停 / 播放、←/→ 切歌。
4. 「🎧 AI 推歌」：AI 读取最近对话判断情绪，从曲库挑歌并显示推荐理由；「🎲 随机来一首」直接随机播放。
5. 「🗂 曲库管理」：▶ 立即播放、❤ 收藏、🗑 删除（仅自己上传的歌曲）；「📤 上传音乐 / 歌词」同时上传同名 `.mp3` + `.lrc` 自动配对同步歌词。
6. 「🌐 在线搜歌」：输入英文关键词（如 piano / jazz / folk）点「🔍 搜索」，或在当前情景下点「✨ AI 帮我找」自动生成关键词；点结果前的 ▶ 即可在播放器里直接在线试听；结果下方有「网易云音乐 / QQ 音乐」官方搜索链接，可跳转到官方平台听华语流行原版。
7. 「🎼 音乐版权与署名」：查看内置歌曲的作者、许可协议与来源页面。

## 四、音乐版权与署名

内置歌曲全部为歌手演唱（含 AI 辅助创作人声）的开放授权作品，来自 Wikimedia Commons，文件已转码为 mp3 存放于 `static/builtin/`。按许可要求保留以下署名：

| 歌曲 | 歌手 | 情景 | 许可 | 来源 |
| --- | --- | --- | --- | --- |
| I Will Remember | Syntharia | 🌙 深夜 | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Syntharia_-_I_Will_Remember_(song_about_Internet_%26_data_collection_%26_AI_realized_with_suno_AI).opus) |
| Am I Just A Mimic | Syntharia | 📚 专注 | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Syntharia_-_Am_I_Just_A_Mimic_(made_with_Suno_AI).opus) |
| Scarborough Fair | Makemi | ☀️ 清晨 | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Scarborough_Fair.ogg) |
| Ailsa's Lullaby (Vocal) | Axletree | 💤 睡前 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Axletree_-_02_-_Ailsas_Lullaby_Vocal_Version.ogg) |
| My God Is Science | Syntharia | 💗 治愈 | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Syntharia_-_My_God_Is_Science_(realized_with_Suno_AI).opus) |
| Everybody Up | Sascha Ende | ⚡ 活力 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Everybody_Up_by_Sascha_Ende.mp3) |
| Monkeys At Typewriters | Sj | 🎈 玩趣 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Monkeys_At_Typewriters.mp3) |

许可说明：

- **CC BY**：保留署名即可免费使用、再分发；**CC BY-SA**：改编作品需以相同许可分享；**CC0**：作者放弃著作权，无使用限制。
- 歌词：Syntharia 三首歌词取自对应 Wikimedia Commons 文件页；Scarborough Fair 为传统民谣（公有领域歌词）。
- 说明：Syntharia 系列由作者使用 Suno AI 辅助创作并以 CC BY 3.0 公开发布，部分来源页存在范围讨论，若用于商业场景请以来源页面为准复核。
- 音频仅做了格式转码（ogg/opus → mp3 160kbps），未修改作品内容；如需再分发请继续保留上表署名。

## 五、常见问题（FAQ）

### 为什么不能通过登录 QQ 音乐 / 网易云账号来听歌？

- **没有官方开放接口**：QQ 音乐、网易云音乐均未向第三方网页开放「账号授权登录 + 获取播放地址」的官方 API，会员曲库受版权协议限制，只能在各自官方 App / 官网内播放。
- **非官方接口有风险**：网上流传的第三方「网易云 / QQ 音乐 API」都是逆向非官方接口，随时可能失效，且存在账号被封禁、版权侵权等风险，本项目不会使用。
- **不收集账号密码**：本应用不会要求你在网页里输入 QQ 音乐 / 网易云账号密码（在第三方网页输入音乐平台账号存在严重安全隐患）。
- **地域限制**：应用部署在海外云服务器上，直接播放国内平台的版权歌曲还会遇到版权地域限制。
- **替代方案**：应用内「🌐 在线搜歌」直接播放 Wikimedia Commons 开放授权曲库（CC / 公有领域，合法且可免费试听），并在结果下方提供「网易云音乐 / QQ 音乐官方搜索」跳转链接 —— 点一下就能去官方平台搜索同款，在官方 App / 网页里登录你的会员账号即可听原版。

## 六、数据库表结构（SQLite `storage/app.db`）

| 表 | 用途 |
| --- | --- |
| `users` | 用户邮箱、昵称、注册 / 最近登录时间 |
| `login_codes` | 验证码哈希、有效期、尝试次数、是否已使用 |
| `chat_messages` | 每个用户的聊天记录（角色 + 内容 + 时间） |
| `user_settings` | 每个用户的陪伴人设配置、`voice_reply`（是否开启 AI 人声回复）、`voice_name` / `voice_rate`（音色偏好与语速）、`voice_clone_uri` / `voice_clone_name`（录音克隆的「我的音色」） |
| `songs` | 曲库：标题、歌手、文件名、歌词文件、上传者、是否内置、情绪 `mood`、主题色 `accent`、播放次数 |
| `favorites` | 用户收藏关系（用户 + 歌曲） |
