================================================================
备份文件映射表 - CodeBuddy VSCode Extension 文件备份
================================================================
创建时间: 2026-05-10
目的: 将修改过的和关键的扩展文件备份到 /workspace 下长久保留

================================================================
文件映射表
================================================================

1. index.js.bak.original
   原始路径: /root/.vscode-server/extensions/tencent-cloud.coding-copilot-4.3.20019762-universal/out/extension/index.js.bak
   说明: 修改前的原始 index.js 备份（扩展自动创建的 .bak 文件）
   MD5: 641b2297bc1508bd6c40bac2f60dffd0
   大小: 17,079,106 bytes

2. index.js.modified
   原始路径: /root/.vscode-server/extensions/tencent-cloud.coding-copilot-4.3.20019762-universal/out/extension/index.js
   说明: 已修改的 index.js（baseUrl 修改后）
   MD5: 25ab85c5364095c50957fbd8c4ed6aa8
   大小: 17,079,469 bytes
   修改内容: prepareModel 函数中 baseUrl 赋值从 `${re.endpoint}/v2`||"" 改为 _e.url||`${re.endpoint}/v2`||""

3. product.json
   原始路径: /root/.vscode-server/extensions/tencent-cloud.coding-copilot-4.3.20019762-universal/product.json
   说明: 内部版产品配置（包含25个模型定义、12个Agent、端点等）

4. product.external.json
   原始路径: /root/.vscode-server/extensions/tencent-cloud.coding-copilot-4.3.20019762-universal/product.external.json
   说明: 外部版产品配置（codebuddy.ai 域名端点、17个模型、8个Agent）

5. product.internal.json
   原始路径: /root/.vscode-server/extensions/tencent-cloud.coding-copilot-4.3.20019762-universal/product.internal.json
   说明: 内部版产品配置（copilot.tencent.com 域名端点，与 product.json 相同）

6. package.json
   原始路径: /root/.vscode-server/extensions/tencent-cloud.coding-copilot-4.3.20019762-universal/package.json
   说明: VSCode 扩展的 package.json 清单文件

7. cell.yml
   原始路径: /root/.vscode-server/extensions/tencent-cloud.coding-copilot-4.3.20019762-universal/cell.yml
   说明: Cell.js 构建配置文件

8. models.json
   原始路径: /root/.codebuddy/models.json
   说明: 自定义模型配置文件（Mimo等）
   创建时间: 2026-05-10 (手动创建)

9. fix-acc-config.js
   原始路径: /workspace/fix-acc-config.js
   说明: 用于更新 /etc/profile 中 ACC_PRODUCT_CONFIG_V2 添加 CustomModelsJSON

10. add-mimo-to-product.js
    原始路径: /workspace/add-mimo-to-product.js
    说明: 用于向 product.json 添加 mimo 模型和更新 agent 模型列表

================================================================
扩展目录完整结构
================================================================

/root/.vscode-server/extensions/tencent-cloud.coding-copilot-4.3.20019762-universal/
├── LICENSE.txt
├── cell.yml                          (构建配置)
├── changelog.md
├── integration-mcp/
│   ├── anydev/
│   ├── eop/
│   ├── lighthouse/
│   └── tcb/
├── l10n/                             (国际化)
├── out/
│   ├── extension/
│   │   ├── 378.index.js              (150 bytes)
│   │   ├── 530.index.js              (27,153 bytes)
│   │   ├── 598.index.js              (4,723 bytes)
│   │   ├── 790.index.js              (69,715 bytes)
│   │   ├── 982.index.js              (5,652 bytes)
│   │   ├── builtin/
│   │   ├── index.js                  (17,079,469 bytes - 已修改)
│   │   ├── index.js.bak              (17,079,106 bytes - 原始备份)
│   │   ├── tree-sitter.wasm          (186,526 bytes)
│   │   └── wasm/
│   └── webviews/
├── package.json
├── package.nls.json
├── package.nls.zh-cn.json
├── package.nls.zh-tw.json
├── product.json                      (内部产品配置)
├── product.external.json             (外部产品配置)
├── product.internal.json             (内部产品配置-副本)
├── readme.md
└── resources/
    ├── copilot-mini.png
    ├── copilot.png
    ├── copilot.svg
    ├── icomoon.woff
    ├── icon.woff
    ├── rules.svg
    └── user.svg

总大小: 81MB
