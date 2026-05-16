# Backend Automation Test Cases

| 模块 (Module) | 测试用例ID (Case ID) | 测试函数 (Function) | 测试目的 (Purpose) | 前置条件 (Pre-condition) | 步骤 (Steps) | 预期结果 (Expected Result) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Authentication** | AUTH-001 | `test_login_access_token` | 验证用户登录成功并获取Token | 数据库中存在有效用户 | 1. 使用正确的用户名和密码调用 `/api/auth/login` | 1. 状态码 200<br>2. 响应包含 `access_token`<br>3. `token_type` 为 `bearer` |
| **Authentication** | AUTH-002 | `test_login_wrong_password` | 验证密码错误时的登录失败处理 | 数据库中存在有效用户 | 1. 使用正确的用户名和错误的密码调用 `/api/auth/login` | 1. 状态码 401<br>2. 错误信息提示 `Incorrect username or password` |
| **Authentication** | AUTH-003 | `test_read_users_me` | 验证通过Token获取当前用户信息 | 用户已登录并持有有效Token | 1. 在Header中携带Token调用 `/api/auth/me` | 1. 状态码 200<br>2. 返回的用户名与登录用户一致 |
| **Authentication** | AUTH-004 | `test_read_users_me_unauthorized` | 验证未授权访问受保护接口 | 无 | 1. 不携带Token调用 `/api/auth/me` | 1. 状态码 401 |
| **Novels** | NOVEL-001 | `test_create_novel` | 验证创建小说功能 | 用户已登录 | 1. 调用 POST `/api/novels/`，提交标题、简介等信息 | 1. 状态码 200<br>2. 返回包含新创建小说ID的JSON<br>3. 标题和简介与提交一致 |
| **Novels** | NOVEL-002 | `test_get_novels` | 验证获取小说列表 | 用户已登录，且已创建若干小说 | 1. 调用 GET `/api/novels/` | 1. 状态码 200<br>2. 返回列表包含已创建的所有小说 |
| **Novels** | NOVEL-003 | `test_get_novel_detail` | 验证获取特定小说详情 | 用户已登录，且已知某小说ID | 1. 调用 GET `/api/novels/{novel_id}` | 1. 状态码 200<br>2. 返回该小说的详细信息（ID, 标题等） |
| **Novels** | NOVEL-004 | `test_update_novel` | 验证更新小说信息 | 用户已登录，且已知某小说ID | 1. 调用 PUT `/api/novels/{novel_id}`，提交新标题<br>2. 再次获取该小说详情 | 1. PUT请求返回状态码 200<br>2. 返回的标题为新标题<br>3. 再次查询确认更新已持久化 |
| **Novels** | NOVEL-005 | `test_delete_novel` | 验证删除小说功能 | 用户已登录，且已知某小说ID | 1. 调用 DELETE `/api/novels/{novel_id}`<br>2. 再次尝试获取该小说 | 1. DELETE请求返回状态码 200<br>2. 返回 `{"ok": True}`<br>3. 再次查询返回状态码 404 |
