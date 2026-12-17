# 书库借阅管理系统 · 答辩启动说明

## 一、项目概况
- 主题：**图书馆藏与借阅管理系统**（与课堂员工示例主题不同，数据模型与页面重新设计）
- 技术栈：Python 3.13 + Django 6.1 + MySQL + Bootstrap 3 + jQuery + ECharts（离线）
  （代码只使用 Django 通用 API，Django 4.2 ~ 6.x 均可运行）
- 目录：`C:\Users\30343\Desktop\信息管理系统(1)`
- 解释器：`E:\python\python.exe`（Python 3.13.5，依赖已装好）

## 二、演示账号（密码均为 `123456`）
| 角色 | 用户名 | 密码 | 可见范围 |
| --- | --- | --- | --- |
| 管理员 | `粮食猪` | `9178666` | 全部图书、分类、借阅记录、操作日志，可维护、管理用户与角色、查看统计、导出与批量操作 |
| 普通读者 | `王俊杰`、`谢道驰`、`灭建国`、`小浣熊` | `123456` | 浏览图书目录、查看本人借阅记录、批量归还本人未还记录；管理类页面 403 |

## 三、启动步骤（按顺序执行）
1. 确认 MySQL 已启动（服务名 `MySQL94`，端口 3306），数据库连接配置见 `.env`（库名 `library`，用户 `root`，密码填本机 MySQL 的密码；可参考 `.env.example` 复制一份）。
2. 进入项目目录：
   ```powershell
   cd "C:\Users\30343\Desktop\信息管理系统(1)"
   ```
3. 安装依赖（首次运行/换机器时）：
   ```powershell
   & "E:\python\python.exe" -m pip install -r requirements.txt
   ```
4. 初始化数据库表与演示数据（首次运行，或重建库后执行；可重复执行）：
   ```powershell
   & "E:\python\python.exe" manage.py migrate
   & "E:\python\python.exe" manage.py init_demo
   ```
5. 启动开发服务器：
   ```powershell
   & "E:\python\python.exe" manage.py runserver 127.0.0.1:8001
   ```
6. 浏览器访问：`http://127.0.0.1:8001/login/`

> 更省事：双击项目根目录的 **`启动项目.bat`**，它会自动选解释器 → 迁移 → 初始化数据 → 打开浏览器 → 起服务。
> 若 8001 被占用，可换成其他端口；若库名 `library` 建库失败，注意它是 MySQL 保留字，已在初始化脚本中用反引号处理（当前库已建好，无需重建）。

## 四、任务书 9 大功能对照
| 任务书功能 | 实现位置 |
| --- | --- |
| 1. 用户认证与访问控制 | `views/auth.py` 登录/注销/验证码；`middleware/auth.py` 中间件白名单；密码 `set_password` 哈希存储，Session 会话 |
| 2. 页面框架与模板工程 | `templates/app01/layout.html` 母版继承；顶部导航含下拉分组；静态资源按 `static/` 规范存放 |
| 3. 基础数据管理（弹窗+Ajax+JSON） | 分类、图书列表页：新增/编辑共用弹窗，Ajax 提交，确认后异步删除，局部刷新 |
| 4. 列表增强（分页+搜索） | `utils/pagination.py` 自定义分页（页码省略、保留搜索条件）；图书/借阅关键字搜索；ModelForm（分类、图书、借阅、用户、角色）；出版/借阅/应还日期用日期控件 |
| 5. 表单校验与统一响应 | `utils/response.py` 统一 JSON 结构 `{status,data,error,errors,message}`；ModelForm 校验失败返回字段级错误，前端回填到输入框下方 |
| 6. 业务记录与登录用户关联 | 借阅记录 `BorrowRecord`：状态 `choices`（借阅中/已归还/逾期）；外键关联图书；`borrower` 由后端从 Session 绑定当前登录人，前端不可选 |
| 7. 数据统计与可视化 | `views/chart.py` + `chart.html`；柱状图（各分类图书数量）+ 饼图（借阅状态构成）；数据来自 `Count` 真实聚合；ECharts 离线渲染 |
| 8. 文件上传与媒体管理 | `MEDIA_ROOT/MEDIA_URL` 已配置；图书封面 `ImageField`，FormData Ajax 上传，列表缩略图 + FileReader 本地预览 |
| 9. Excel 批量导入 | `views/book.py: book_multi_import`，openpyxl 解析，按 ISBN 去重跳过，返回新增/跳过数量 |

## 五、扩展功能（对应任务书第五节 8 项）

| 任务书额外功能 | 实现位置 | 演示要点 |
| --- | --- | --- |
| 1. 列表数据导出为 Excel | `views/book.py: book_export`、`views/borrow.py: borrow_export`、`utils/excel.py` | 图书/借阅页「导出当前列表 Excel」，导出会带上当前筛选条件，文件名带时间戳 |
| 2. 用户角色与权限区分 | `views/user_manage.py`、`views/role.py`、`utils/scope.py` | 管理员全菜单；读者只有首页/图书目录/我的借阅，管理页 403 |
| 3. 多条件组合搜索 | `views/book.py: _search_books`、`views/borrow.py: _filtered_borrows` | 图书：关键字＋分类＋状态＋价格区间；借阅：关键字＋状态＋借阅日期区间；翻页保留条件 |
| 4. 批量删除 / 批量状态变更 | `views/book.py: book_batch_delete`、`views/borrow.py: borrow_batch_return` | 图书勾选后批量删除（有借阅记录的自动跳过）；借阅记录批量归还，库存同步 +1 |
| 5. 图表交互增强 | `views/chart.py: chart_borrow_trend`、`chart.html` | 折线图按月份区间筛选借阅/归还趋势；点柱状图跳该分类图书、点饼图跳该状态记录、点折线跳该月借阅 |
| 6. 操作日志 | `models.py: OperationLog`、`utils/oplog.py`、`views/log.py` | `/log/list/` 记录操作人、时间、类型、对象、详情、IP；支持类型/关键字/日期筛选 |
| 7. 首页数据看板 | `views/auth.py: home`、`home.html` | 馆藏种数、分类数、借阅记录、借阅中、今日借阅、逾期未还、有库存可借 |
| 8. 前端实时校验 | `layout.html: libRealtime / libCheckAll` | 输入框失焦即提示（必填、长度、ISBN 格式、数字范围、应还日期不得早于借阅日期），提交前再整体校验一次 |

补充：借阅归还仍保留单独入口，归还后库存 +1、状态回「在架」，重复归还被拦截（原有功能不退化）。

## 六、建议演示顺序（约 6 分钟）
1. 读者 `王俊杰` 登录 → 浏览图书目录 → 打开“我的借阅”，说明读者只能看本人记录；勾选一条未还记录演示「批量归还选中」，库存同步回来。
2. 退出后 `粮食猪` 登录 → 图书目录演示多条件筛选（关键字＋分类＋状态＋价格区间），再点「导出当前列表 Excel」下载当前筛选结果。
3. 新建图书弹窗：故意把 ISBN 写成 `abc`、书名写一个字，失焦即出现红色提示（前端实时校验）；再正常保存，演示封面上传预览。
4. 图书列表勾选两本 → 「批量删除选中」，其中一本有借阅记录会被自动跳过并统计数量。
5. 登记借阅 → 自动绑定当前登录人；借阅记录页演示「归还」与库存联动。
6. 数据统计页：柱状图 + 饼图 + 折线图；切换月份区间查趋势，点柱体/扇区/折线分别跳到对应明细列表。
7. 操作日志页：演示刚才每一步都被记录（谁、何时、哪条数据、什么操作），按“导出/批量操作”类型筛选。
8. 用户/角色管理演示角色区分；最后讲 Excel 批量导入与字段级错误回填。

## 七、代码结构
```
信息管理系统(1)/
├─ manage.py                      # 入口，默认 library.settings
├─ 启动项目.bat                    # 一键：迁移 + 初始化数据 + 起服务
├─ requirements.txt               # 依赖清单
├─ .env                           # 数据库连接（不入库）
├─ library/                       # 项目配置
│  ├─ __init__.py                 # MySQL 驱动入口（mysqlclient 优先，PyMySQL 兜底）
│  ├─ settings.py                 # 应用、模板、MySQL、静态/媒体配置
│  └─ urls.py                     # 全部路由
└─ app01/                         # 业务应用
   ├─ models.py                   # Role/Permission/User/Category/Book/BorrowRecord/OperationLog
   ├─ forms.py                    # 5 个 ModelForm（字段校验、图片校验）
   ├─ middleware/auth.py          # 登录校验中间件（白名单 + request.current_user）
   ├─ context_processors.py       # 按角色生成导航、下发 csrftoken
   ├─ utils/                      # book_status(状态联动) / pagination / response / excel / oplog / scope / uploads / captcha
   ├─ views/                      # auth / category / book / borrow / chart / log / user_manage / role
   ├─ management/commands/        # init_demo（演示数据）、sync_book_status（状态校正）
   ├─ test_book_status.py         # 10 个回归测试
   ├─ templates/app01/            # layout + 11 个业务页面
   └─ static/                     # bootstrap3 / jquery / echarts / 自定义样式
```

## 八、自检与测试命令
```powershell
& "E:\python\python.exe" manage.py check            # 系统自检
& "E:\python\python.exe" manage.py test app01 -v 2  # 10 个单元测试（会自动建 test_library 库）
& "E:\python\python.exe" manage.py sync_book_status # 图书状态与借阅记录批量校正（可加 --dry-run 预检）
& "E:\python\python.exe" selftest_borrow_manage.py   # 借阅+图书管理 39 项功能自检（全程事务内执行，结束回滚，不动演示数据）
```

## 九、本次整理修复记录（2026-12-17）
1. **补回丢失的核心模块** `app01/utils/book_status.py`：原文件在下载时只剩 0 字节的 `.crdownload` 残骸，导致 `book.py`、`borrow.py`、`init_demo`、`sync_book_status`、单元测试全部导入失败。按调用契约重建，提供 `STATUS_SHELF/OUT/LOST`、`UNRETURNED_STATUS`、`active_borrow_count`、`resolve_status`、`resolve_status_text`、`sync_book_status`、`sync_books`。
2. **补回丢失的页面** `templates/app01/user_list.html`：用户管理页原先 500（TemplateDoesNotExist）。按现有 role_list 风格重建，含搜索、新建/编辑弹窗、重置密码、删除确认、前端实时校验。
3. **修复启动即报错**：`library/__init__.py` 里 PyMySQL 把自己伪装成 MySQLdb 1.4.6，Django 要求 ≥2.2.1 直接拒绝启动。改为优先用 mysqlclient、缺失时才回退 PyMySQL 并把 `version_info` 修正到 2.2.1。
4. **修正数据库连接**：`.env` 的密码是原开发机的，已改成本机 MySQL 的 root 密码（写在 `.env` 里，不入库）；确认 MySQL 9.4 的 `library` 库可用，已执行 `migrate`（补 `0002_operationlog`）与 `init_demo`。
5. **加固验证码**：原来硬编码 `C:\Windows\Fonts\arial.ttf`，换机器没这个字体就登录页 500；改为多字体候选 + Pillow 默认字体兜底。
6. **整理工程文件**：删除 2 个下载残骸（`.crdownload`）和过期运行日志；补齐 `.gitignore`；`requirements.txt` 与实际验证环境对齐（Django 4.2~6.x、mysqlclient 优先、去掉未使用的 requests）；新增 `启动项目.bat`。
7. **回归验证**：`manage.py check` 0 问题；10 个单元测试全通过；管理员 15 个页面/接口、读者 3 个页面 + 5 个越权页均返回预期状态码；用户/分类/图书/借阅的增删改查与 Excel 导出在事务内跑通。

## 十、第二版功能扩展（2026-12-17）

### 1. 读者可直接借书
- 新增接口 `POST /book/borrow/<图书ID>/`（`views/book.py: book_borrow`）：借阅人由后端绑定当前登录人（前端无法指定），默认借期 30 天。
- 图书目录每一行新增「借阅」按钮，读者自己就能借；三种情况按钮自动置灰并说明原因：
  - 图书已标记「遗失」→ 停借；
  - 自己已借这本书且未归还 → 「已在借」（防重复借阅）；
  - 馆藏全部借出（`stock <= 0`）→ 「无库存」。
- 借阅成功后库存 −1、在架状态自动联动为「借出」、写一条操作日志，并提示应还日期；随后可在「我的借阅」里自助归还。
- 「借阅记录」页的「登记借阅」按钮也对读者开放（借阅人同样强制为本人），管理员界面不变。

### 2. 界面背景改为白色
- 新增 `app01/static/css/theme-light.css`（白色主题）：白底、白色面板与卡片、浅灰描边与表头、白底表单、浅色状态徽章、浅色滚动条。
- `layout.html` 改为引用 `theme-light.css`；`theme-dark.css` 原文件保留，想回暗色把这一行换回去即可。
- 登录页同步改为白色观感：右栏白底深字，左侧大图做浅色蒙版当背景纹理，标题改为深色 + 深金渐变。
- `chart.html` 的 ECharts 轴标签、tooltip、网格线由深色配色改成浅色配色，白底上依然清晰。

### 3. 验证码改为 1 个字母
- `utils/captcha.py`：图片 110×40，只画 **1 个大写字母**（去掉易混的 I / L / O），字符居中放大，保留少量干扰点线。
- `views/auth.py`：输入去空格、统一大写后比对，输入那 1 个字母即通过；输错仍提示「验证码错误，请输入图中的 1 个字母」，验证码照旧一次性有效。
- 登录页验证码输入框 `maxlength=1`，提示文案改为「验证码为 1 个字母，输对即可通过」。

> 演示提示：改了模板或静态文件后要重启 `runserver` 才看得到效果（Django 会缓存已编译的模板）。

### 本次验证结果
- `manage.py check`：0 问题；`manage.py test app01`：10 个测试全部通过。
- 读者 `wg` 实测：`/book/list/` 出现「借阅」按钮 → 借出成功（库存 3→2，生成记录与应还日期）→ 重复借阅被拦 → 自助归还库存回到 3；`/borrow/list/` 读者可见「登记借阅」。
- 验证码实测：小写输入同样通过；输入错误字母被拦。

### 4. 借阅与管理功能复查（39 项全部通过，含 1 处缺陷修复）
复查范围：图书增删改查与表单校验、读者自助借阅、管理员登记借阅、自助/批量归还、删除与批量删除、多条件筛选、Excel 导入导出、状态联动口径、权限隔离，共 39 项全部通过（脚本在事务内执行后回滚，未改动演示数据）。

修复的缺陷：读者 POST `/borrow/add/` 时伪造 `status=2`（已归还），会生成一条“已归还”记录却照样扣库存，导致库存与在借数永久对不上。
现在非管理员提交时由后端强制：**状态=借阅中、借阅日期=当天、应还日期=当天+30 天**；管理员的登记表单仍可自定义日期与状态。
