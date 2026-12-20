# 完善 .gitignore 并准备提交 GitHub 仓库

- 补全根目录 `.gitignore`：忽略 Python 缓存、虚拟环境、PyInstaller 的 `build/` 与 `dist/`、本地 `output/` / `backup/` / `save_backups/`。
- 明确禁止提交 `Data0.bdt`、`.bhd`、`.sl2` 等游戏本体与玩家存档文件。
- 忽略重复的 Stitch 原型压缩包，保留已解压的设计稿目录。
- 忽略密钥、IDE 与系统临时文件，便于将源码提交到 `https://github.com/dingdangdog/ggtools.git`。
