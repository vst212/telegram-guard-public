# 验证系统升级 - 10 种验证类型 + 30 秒超时

## 总结

✅ **验证时间：30 秒**（从 180 秒减少 83%）
✅ **验证类型：10 种**（从 3 种扩展）
✅ **最小解答时间：0.5 秒**（从 1.5 秒减少）

---

## 10 种验证类型

| # | 类型 | 说明 | 示例 |
|---|------|------|------|
| 1 | math_basic | 加法问题（11-49范围） | 23 + 45 = ? |
| 2 | math_multiply | 乘法问题（3-12范围） | 7 × 8 = ? |
| 3 | math_mixed | 混合运算（加乘减） | 5 × 6 + 3 = ? |
| 4 | text_code | 随机字符验证 | 输入显示的 6 个字符 |
| 5 | button | 按钮点击验证 | 点击"我不是机器人" |
| 6 | logic | 逻辑/知识问题 | 法国首都是？→ Paris |
| 7 | pattern | 模式识别 | 找出不同的：🔴 🔴 🟡 🔴 |
| 8 | scramble | 单词解码 | 解码：raeb → bear |
| 9 | sequence | 序列完成 | 2,4,6,8,? → 10 |
| 10 | emoji | 表情符号验证 | 这是水果吗？🍎 → yes |

---

## 时间设置

- **默认超时**: 30 秒（可通过 `/captchatimeout` 命令调整）
- **最小求解时间**: 0.5 秒
- **最大尝试次数**: 2 次

---

## 答案匹配逻辑

| 验证类型 | 匹配方式 | 示例 |
|---------|--------|------|
| 数学 | 精确数值比较 | "58" == str(int(58)) |
| 文本/逻辑 | 不区分大小写，去空格 | "PARIS" ≈ "paris" |
| 多选项 | 支持 `\|` 分隔符 | "🟡\|yellow" 都可接受 |
| 通用 | 去除空格和换行 | "a b c" ≈ "abc" |

---

## 实现细节

### 新增函数

```python
# 生成器
_logic_problem()      # 逻辑谜题
_sequence_problem()   # 序列完成
_scramble_problem()   # 单词解码
_pattern_problem()    # 模式识别
_emoji_problem()      # 表情验证
_get_button_choices() # 按钮选项生成

# 修改的核心函数
build_puzzle()        # 返回 (question, answer, choices, type)
send_captcha()        # 支持 10 种类型
gate()                # 灵活的答案匹配
on_callback()         # 更新拼图支持
```

### 新增常量

```python
DEFAULT_CAPTCHA_TIMEOUT = 30
MIN_SOLVE_SECONDS = 0.5
VERIFICATION_TYPES = [10 种类型列表]
LOGIC_PUZZLES = [5 个逻辑问题]
SEQUENCES = [5 个序列]
WORD_SCRAMBLES = [5 个单词]
PATTERN_QUESTIONS = [3 个模式]
EMOJI_VERIFY = [3 个表情问题]
```

---

## 命令使用

### 查看/设置验证模式
```
/captcha                    # 显示当前模式和所有可用类型
/captcha logic              # 切换到逻辑验证
/captcha scramble           # 切换到解码验证
/captcha off                # 关闭验证
```

### 设置超时时间
```
/captchatimeout 30          # 设置为 30 秒
/captchatimeout 2m          # 设置为 2 分钟
/captchatimeout             # 显示当前超时
```

---

## 验证示例输出

```
✅ 10 Verification Types:
  1. math_basic
  2. math_multiply
  3. math_mixed
  4. text_code
  5. button
  6. logic
  7. pattern
  8. scramble
  9. sequence
  10. emoji

✅ Timeout: 30 seconds (5x faster)
✅ Min Solve: 0.5 seconds (3x faster)

Sample Puzzles:
  Math: 7 × 8 + 2 = 58
  Logic: What is the capital of France? → paris
  Sequence: 2, 4, 6, 8, ? → 10
  Scramble: raeb → bear
  Pattern: Which is different? 🔴 🔴 🟡 🔴 → 🟡
  Emoji: Is this an animal? 🌲 → no
```

---

## 文件修改

**修改文件**: `guard/captcha.py`

- 第 71-123 行：新增 10 种验证类型常量和问题数据库
- 第 155-193 行：新增 6 个拼图生成函数
- 第 213-269 行：修改 `build_puzzle()` 返回类型包含
- 第 271-330 行：修改 `send_captcha()` 支持所有 10 种类型
- 第 371-408 行：修改 `gate()` 灵活匹配所有类型答案
- 第 419-460 行：修改 `on_callback()` 和命令处理器
- 第 587-623 行：修改 `cmd_timeout()` 最小值从 15 秒改为 10 秒

---

## 兼容性

✅ 向后兼容现有的 `math` 和 `text` 模式
✅ 现有的 `button` 模式自动转换为 `math_basic`
✅ 现有的超时设置继续有效（新默认值为 30 秒）

---

## 验收标准

- [x] 验证时间减少到 30 秒
- [x] 添加 10 种不同的验证类型
- [x] 所有验证类型都能正确生成和验证
- [x] 答案匹配支持多种格式（大小写不敏感、去空格等）
- [x] 代码编译无错误
- [x] 所有新函数都可导入和使用

