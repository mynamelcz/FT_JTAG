# 贡献指南

感谢您对 FT_JTAG 项目的关注！我们欢迎各种形式的贡献。

## 报告 Bug

如果您发现了 bug，请在 GitHub Issues 中提交，并提供以下信息：

- 详细的问题描述
- 复现步骤
- 预期行为和实际行为
- 您的环境信息（Python 版本、操作系统、FTDI 设备型号）
- 相关的错误日志或截图

## 功能请求

如果您有新功能的想法，请在 GitHub Issues 中提交功能请求，并说明：

- 功能的详细描述
- 使用场景和需求背景
- 可能的实现方案（可选）

## 代码贡献流程

1. **Fork 仓库**
   - 点击 GitHub 页面右上角的 "Fork" 按钮

2. **克隆您的 Fork**
   ```bash
   git clone https://github.com/YOUR_USERNAME/FT_JTAG.git
   cd FT_JTAG
   ```

3. **创建特性分支**
   ```bash
   git checkout -b feature/your-feature-name
   ```

4. **进行修改**
   - 编写代码
   - 确保代码符合项目风格
   - 添加必要的文档和注释

5. **提交更改**
   ```bash
   git add .
   git commit -m "描述您的更改"
   ```

6. **推送到您的 Fork**
   ```bash
   git push origin feature/your-feature-name
   ```

7. **提交 Pull Request**
   - 在 GitHub 上打开您的 Fork
   - 点击 "New Pull Request"
   - 填写 PR 描述，说明您的更改

## 代码风格

- 遵循 PEP 8 Python 代码风格指南
- 使用有意义的变量名和函数名
- 为复杂逻辑添加注释
- 保持函数简洁，单一职责

## 文档

- 为新功能添加文档说明
- 更新 README.md（如果需要）
- 在 examples/ 目录添加示例代码（如果适用）
- 更新 CHANGELOG.md

## 提交信息规范

提交信息应该清晰描述更改内容：

- `feat: 添加新功能`
- `fix: 修复 bug`
- `docs: 更新文档`
- `refactor: 重构代码`
- `test: 添加测试`

## 行为准则

- 尊重所有贡献者
- 保持友好和专业的交流
- 接受建设性的反馈
- 关注项目目标和用户需求

感谢您的贡献！
