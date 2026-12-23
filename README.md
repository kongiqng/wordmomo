# 🎧 WordMomo · AI 智能陪伴 + 歌词音乐播放器

基于 **Streamlit + OpenAI 兼容接口（OpenAI / DeepSeek）+ SQLite** 的网页应用：

- 🔐 **邮箱验证码登录 / 退出**：首次登录自动注册；验证码存数据库（哈希 + 5 分钟有效期 + 60 秒冷却 + 最多尝试 5 次）；用户数据全部落库
- 💬 **AI 智能陪伴**：流式回复、可配置人设（名字 / 性格 / 回复风格），聊天记录按用户持久化在 SQLite
- 🎵 **音乐馆 + 歌词模式**：自定义 HTML 播放器（旋转唱片、进度拖动、音量、单曲循环），LRC 逐句高亮同步滚动，支持「📖 歌词模式」沉浸放大；点击歌词可跳转进度
- 🎧 **AI 推歌**：根据最近的聊天情绪，让 AI 从曲库里挑一首歌并给出推荐理由
- 📤 **上传与管理**：支持上传 mp3 / wav / ogg / m4a / flac 与 .lrc 歌词（同名自动配对）、收藏、删除自己上传的歌曲
- 🎼 **开箱即用**：首次启动自动合成一段 32 秒示例曲目《星夜漫游》+ 同步歌词，无需准备素材

## 目录结构

```
app.py                      # Streamlit 主程序（登录页 / 聊天 / 音乐馆）
modules/
  config.py                 # 路径、Secrets / 环境变量读取
  db.py                     # SQLite：users / login_codes / chat_messages / user_settings / songs / favorites
  auth.py                   # 验证码登录、退出、会话管理
  mailer.py                 # SMTP 发送验证码邮件
  ai.py                     # OpenAI 兼容接口：陪伴聊天流式回复 + AI 推歌
  music.py                  # 示例曲合成、上传处理、LRC 读取、播放器 HTML 构建
  player_template.py        # 自定义播放器 HTML/JS 模板（歌词同步核心）
.streamlit/config.toml      # 开启静态资源服务（音频通过 /app/static/music/ 访问）与主题
.streamlit/secrets.toml.example  # 密钥配置示例
static/music/               # 音乐文件与 .lrc 歌词（运行时自动创建）
storage/app.db              # SQLite 数据库（运行时自动创建）
Dockerfile / requirements.txt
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
- 未配置 AI Key 时，聊天会提示未配置，音乐与登录功能不受影响。

### 密钥配置项（`.streamlit/secrets.toml` 或环境变量均可）

| 配置项 | 说明 |
| --- | --- |
| `AI_API_KEY` | AI 接口密钥（也兼容 `OPENAI_API_KEY` / `DEEPSEEK_API_KEY`） |
| `AI_BASE_URL` | 接口地址：DeepSeek 填 `https://api.deepseek.com`，OpenAI 填 `https://api.openai.com/v1` |
| `AI_MODEL` | 模型名，如 `deepseek-chat`、`gpt-4o-mini` |
| `SMTP_HOST` / `SMTP_PORT` | 邮箱 SMTP 服务器，如 QQ 邮箱 `smtp.qq.com` / `465` |
| `SMTP_USER` / `SMTP_PASSWORD` | 发件邮箱与 **SMTP 授权码**（不是登录密码） |
| `SMTP_SSL` | 465 端口填 `true`；587 端口填 `false`（自动 STARTTLS） |

## 二、发布到网上

### 方式 A：Streamlit Community Cloud（免费，最简单）

1. 把本项目推到 GitHub 仓库（`.gitignore` 已排除 `secrets.toml`、`storage/` 和音乐文件）。
2. 打开 <https://share.streamlit.io> → **Create app** → 选择仓库，入口文件填 `app.py`。
3. 在 **Advanced settings → Secrets** 粘贴 `.streamlit/secrets.toml.example` 的内容并换成真实值。
4. Deploy，几十秒后即可获得公网地址 `https://xxx.streamlit.app`。

> 注意：Community Cloud 的文件系统是临时的，重启会丢失 SQLite 数据和上传的音乐（示例曲会自动重建，验证码演示模式也能登录）。要长期保存用户数据请用方式 B 挂载持久化磁盘。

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
2. 左侧：与 AI 陪伴角色聊天；侧边栏可修改人设（名字 / 性格 / 回复风格）、清空聊天记录、退出登录。
3. 右侧：播放器默认播放示例曲目《星夜漫游》，点「📖 歌词模式」进入沉浸歌词；点击歌词行可跳转进度。
4. 「🎧 AI 推歌」：AI 读取最近对话判断情绪，从曲库挑歌并显示推荐理由。
5. 「📤 上传音乐 / 歌词」：同时上传同名 `.mp3` + `.lrc` 自动配对同步歌词；只传 `.lrc` 会绑定同名的已有歌曲。

## 四、数据库表结构（SQLite `storage/app.db`）

| 表 | 用途 |
| --- | --- |
| `users` | 用户邮箱、昵称、注册 / 最近登录时间 |
| `login_codes` | 验证码哈希、有效期、尝试次数、是否已使用 |
| `chat_messages` | 每个用户的聊天记录（角色 + 内容 + 时间） |
| `user_settings` | 每个用户的陪伴人设配置 |
| `songs` | 曲库：标题、歌手、文件名、歌词文件、上传者、播放次数 |
| `favorites` | 用户收藏关系（用户 + 歌曲） |
