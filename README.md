# 星辰识字 · 天体图鉴（cosmic-hanzi）

以**宇宙天体**为主题的儿童识字闯关 Web H5。零构建、纯静态，可直接部署 Cloudflare Pages。天体图鉴 v4：11 大类 1200 颗、四档稀有度随机掉落、直径与质量（kg）入卡。

## 玩法与数据

- 字库：`word-bank.js`（统一 2536 字 = 《现代汉语常用字表》2500 常用字全覆盖 + 36 表外字，全量带拼音，按笔画顺序，生成脚本 `scripts/build_word_bank.py`），逐字自评「认识 / 不认识」。
- 关卡：双入口独立赛道，全局 67 关按字集拆成两条不重叠路线（启蒙闯关 1–40 关 / 1200 字：启蒙段 1–20 带拼音 + 巩固段 21–40 脱拼音，6 字/页大字格；小学闯关 41–67 关 / 1336 字：8 字/页紧凑格）；两路进度共用 `hz_progress_<用户>`、各自独立解锁，听音检验共享并自动汇聚两路解锁的字；错字本、识字库、毕业证书。
- 组词：`word-groups.js` 由 `scripts/build_word_groups.py` 生成，优先天体/天文词汇（270 字含天文组词，含 72 天体名与常见星座）。
- 星徽章：38 枚，按累计认字数阶梯解锁（NO.0 认 1 字即得，NO.37 需 2536 字）。
- **天体图鉴 v4：11 大类 1200 颗**，不固定顺序、不剧透下一张：
  - 两条闯关赛道均「一页一小关」：认完本页全部字后立即做本页听声小测，全对调用 `atlas-engine.js` 随机掉落 1 张（有错可订正重测，按 `hz_page_checked_<用户>` 防重复领取）；共享「听音检验」每答对 8 题随机掉 1 张，共用 `hz_atlas_<用户>`。
  - 任务条与预览弹窗只显示神秘卡背与「还差 X 字 · 四档随机掉落」，不显示下一张天体名。
  - 图鉴页按 11 大类分区，类内按直径由大到小排列；未获得卡片加黑白面纱 + 右上小锁，点击不影响正常显示。
  - 卡面详情显示直径、质量（**kg**，科学计数法；无可靠数据不硬编）、简介与星野笔记链接。
  - 所有天然卫星带中文专名（如「土卫六泰坦」「木卫三盖尼米德」「土卫八伊阿珀托斯」）。
- 听音检验（`quiz.html`，共享入口）：基于启蒙/小学两路解锁的字（`hz_progress_<用户>`）听天体化词组 4 选 1，干扰项在笔画邻近区间随机、偶尔掺同音；答错追加 `mark:'no'` 进错字本（不覆盖原 `ok`，星力/勋章不回退），组末复考。

## 十一大类与稀有度（1200 颗）

| # | 大类 | 稀有度池 | 颗数 | 图标 |
|---|---|---|---|---|
| 1 | 天然卫星 | 普通 | 82 | `assets/cat-icons/moon.svg` |
| 2 | 行星 & 矮行星 | 普通 | 41 | `assets/cat-icons/planet.svg` |
| 3 | 小行星 | 普通 | 338 | `assets/cat-icons/asteroid.svg` |
| 4 | 彗星 | 稀有 | 120 | `assets/cat-icons/comet.svg` |
| 5 | 恒星 | 稀有 | 387 | `assets/cat-icons/star.svg` |
| 6 | 多星系统 | 稀有 | 27 | `assets/cat-icons/multiple_star.svg` |
| 7 | 星团 | 稀有 | 27 | `assets/cat-icons/cluster.svg` |
| 8 | 星云 | 稀有 | 91 | `assets/cat-icons/nebula.svg` |
| 9 | 星系 | 史诗 | 49 | `assets/cat-icons/galaxy.svg` |
| 10 | 黑洞 | 传说 | 15 | `assets/cat-icons/black_hole.svg` |
| 11 | 大尺度结构 | 传说 | 23 | `assets/cat-icons/structure.svg` |

四档稀有度池：普通 461 / 稀有 652 / 史诗 49 / 传说 38。抽卡权重随已收集数 N 递增（新手高概率普通，后期稀有/史诗/传说逐步放开），档内等概率、空档权重自动重分配，并带连续普通与长旱隐形抬升；每颗天体独立，不要求收集满某类。

数据键：认读进度 `hz_progress_<用户>`（两路共用）、天体收藏 `hz_atlas_<用户>`、页末领卡 `hz_page_checked_<用户>`、用户档案 `hz_users` / `hz_current`。项目未发布，无旧版迁移逻辑。

**调整清单**：编辑唯一真源 `scripts/atlas-roster.csv`（UTF-8 BOM，Excel 可直接改），然后执行下面的重建命令；对照 `天体清单.md` / `天体清单.html`。天体元数据来自[星野笔记](https://astro-blog-eqt.pages.dev/)。

## 本地局域网调试

```bash
node start-local.mjs          # 默认 6631，绑定 0.0.0.0，打印所有局域网 IP
node start-local.mjs 6688     # 指定端口
```

`Cache-Control: no-cache`，改完文件刷新即生效；手机连同一 WiFi 打开打印的局域网地址即可。存档使用 `localStorage`（`hz_users` / `hz_current` / `hz_atlas_<用户>` / `hz_atlas_state_<用户>`），多孩档案互不干扰。

## 素材与数据重建

```bash
C:\Users\99432\.venv\Scripts\python.exe scripts/expand_roster.py              # 合并本机权威目录（astro.json / catalog-bright.json）到 scripts/atlas-roster.csv
C:\Users\99432\.venv\Scripts\python.exe scripts/render_expansion_cards.py --phase ref   # 真实星野笔记原图合成 3:4
C:\Users\99432\.venv\Scripts\python.exe scripts/render_expansion_cards.py --phase gen   # IAU 亮星按光谱温度 AI 生成（17 RPM，幂等）
C:\Users\99432\.venv\Scripts\python.exe scripts/build_atlas.py                # 校验 CSV 与 768×1024 / 450×600 图片尺寸，生成 atlas-data.js
C:\Users\99432\.venv\Scripts\python.exe scripts/build_cat_icons.py            # 重建 11 类图标 + 4 档稀有度徽章 SVG
C:\Users\99432\.venv\Scripts\python.exe scripts/build_atlas_list.py           # 重建 天体清单.md / 天体清单.html
```

- 全部 1200 张卡图统一为 **3:4 竖版满幅**：默认普通版 `450×600`（约 20.4 MB 后台预热）；高清版 `768×1024`（约 58.8 MB，适合保存/打印 A4，默认不下载）。
- **三级缓存 / 后台异步加载**：SW 首次启动只预缓存核心页面与脚本（约 4.3 MB，启动页显示具体 MB 数字），不阻塞启动；激活后后台分批预热普通版缩略图；设置页提供「下载高清版」按钮，下载完成后可在设置页或图鉴页右上角切换普通/高清。
- 素材来源：星野笔记真实 NASA 原图优先（131 张本地合成），IAU 专名亮星按真实光谱温度 AI 差异化生成（282 张），其余沿用 v3.1 卡图（210 张）。
- 真实影像优先：星野笔记 NASA 原图、NASA Image API、用户提供的拉尼亚凯亚原图，3:4 满幅合成后走豆包 `/v1/images/edits` 轻度润色；新增恒星按真实光谱色与辨识特征走 `/v1/images/generations`。缓存 `atlas/raw-polished/`，重复执行不重复计费。
- 朗读用浏览器内置 `speechSynthesis` 调设备自带中文 TTS（`hz-audio.js`），无需语音包、无需下载；点字、组词、天体名均可点读，设置页「点字发音」可开关。

## 部署 Cloudflare Pages

- Build command：留空（纯静态）
- Output directory：`.`
- 无需环境变量、无需 Node 构建。
