# Subcommand: `/guide verify`

管理项目根目录 `verifiers/` 下的验证集合，或触发执行验证与变更漂移检查。

## 1. 目录结构与边界约定

项目级验证统一收敛在根目录 `verifiers/` 下，各条目原地演进，版本记录直接依赖 Git 历史：

```text
verifiers/
├── README.md                          # 验证目录说明与常用命令
├── verify                             # 统一命令行入口（负责执行脚本与列出各分类条目）
├── lib/                               # （可选）多脚本共用的公共代码
├── scripts/                           # 确定性门禁、架构边界扫描、单元测试串联与沙箱冒烟脚本
│   ├── 00-unit-tests.sh               # 单文件形态：<id>-<name>.<ext>
│   ├── 01-module-boundary.mjs
│   └── 02-readonly-sync/              # 目录形态：需附带样本文件或辅助脚本时使用
│       ├── run.mjs                    # 目录入口约定为 run.<ext>（或可执行文件 run）
│       └── samples/
├── features/                          # 面向用户表面的描述性功能测试
│   ├── HARNESS.md                     # 应用驱动底座说明（当前状态见第 3 节）
│   ├── 01-emergency-recall.md         # 单文件形态：<id>-<name>.md
│   └── 02-channel-sync/               # 目录形态：需附带预设输入数据或辅助脚本时使用
│       ├── README.md
│       └── seed.sql
└── formals/                           # 竞态、状态机与并发不变量的形式化验证
    └── 01-session-epoch/              # 目录形态：<id>-<name>/
        ├── README.md                  # 验证承诺、边界假设、覆盖路径与 verified_commit
        ├── model.tla
        └── model.cfg                  # 若配齐自动检验命令，可同目录放置 run.<ext>
```

与其他目录的分工边界：
- 语言框架原生的函数级单元测试（如 `tests/*.test.ts`、`src/**/*.test.ts`、`pytest` 的 `tests/`、Go 的 `*_test.go`）继续保留在各语言生态约定的默认位置，通过 `verifiers/scripts/00-unit-tests.*` 串联调用，不强行搬入 `verifiers/`。
- `specs/` 仅存放架构与设计规范（说明允许什么、禁止什么及原因）；证明代码未违规的可执行脚本、功能验证步骤与状态模型统一放入 `verifiers/`。

## 2. 元数据声明与统一入口命令

`verifiers/verify` 通过轻量元数据识别每个验证项的标题、执行层级（`tier`）、关联源码前缀（`scope`）与上次确认一致的提交哈希（`verified_commit`）：

- 脚本文件（`scripts/<id>-<name>.<ext>` 或 `run.<ext>`）在文件前 30 行注释中声明：
  ```js
  // @title: 连接器隔离与目录读取静态检查
  // @tier: fast
  // @scope: src/, packages/connector-
  ```
  其中 `@tier` 取值为 `fast`（默认，毫秒至秒级静态检查或单测）或 `smoke`（涉及临时目录、数据库或子进程的较慢冒烟检查）。
- Markdown 文档（`features/` 与 `formals/` 下的 `.md` 或 `README.md`）在顶部 `+++` 或 `---` frontmatter 中声明：
  ```toml
  +++
  title = "救急撤回防抖与连续多选验证"
  scope = ["src/renderer/app/message-management-page", "src/main/services/dws"]
  verified_commit = "ebfd056"
  +++
  ```

统一入口脚本 `verifiers/verify` 支持的子命令：
- `./verifiers/verify init [repo_root]`
  在目标仓库初始化 `verifiers/` 目录结构与入口脚本（首次接入时也可直接运行本技能目录下的 `python3 <guide-skill-dir>/scripts/verify init .`）。
- `./verifiers/verify run [id ...] [--tier fast|smoke|all] [--changed] [--since REF] [--formal]`
  执行 `scripts/` 中匹配的确定性脚本（传入 `--formal` 或指定形式化条目 ID 时一并执行 `formals/` 下配置了 `run.<ext>` 的模型检验）。脚本以仓库根目录为工作目录运行，环境变量自动注入 `VERIFY_REPO_ROOT`、`VERIFY_DIR` 与 `VERIFY_ITEM_DIR`。任一脚本退出码非 0 时打印捕获输出并返回非 0 状态码。
- `./verifiers/verify list [all|scripts|features|formals] [--changed] [--since REF] [--json]`
  列出指定分类下的验证项及其关联路径与状态：当工作区修改命中 `scope` 时标为 `modified`；当 `verified_commit..HEAD` 之间有提交改动了 `scope` 内的源码但尚未重验更新哈希时标为 `stale`。

## 3. 各分类编写要求与 Harness 现状说明

- `verifiers/scripts/`
  优先将重复发生过的错误、跨模块引用禁令、脱敏检查、文档断链检查与沙箱只读断言写成确定性脚本。报错输出直接指明违规文件路径、行号与修复方式。新增检查时，先在本地构造一处违规确认脚本能抓出失败，再恢复代码提交。
- `verifiers/features/` 与 `HARNESS.md` 现状说明
  关于应用驱动底座（`verifiers/features/HARNESS.md`）：如何跨项目统一拉起真实应用实例、隔离临时运行数据、探活检查、留存截图或数据库证据以及安全清理测试进程，「我们还没想好」。在创建或维护 `HARNESS.md` 时，直接写明「我们还没想好」这一现状（或仅补充当前项目已知的手工启动注意事项），不要凭空编造未定型的通用驱动框架。
  现阶段各个 `features/<id>-<name>` 文档保持精简，写清前置状态、用户视角的操作路径以及可判定的预期结果即可。
- `verifiers/formals/`
  仅针对出错代价高且常规测试难以覆盖的并发、重试、跨进程时序或状态机建立模型（例如配合 TLA+ / TLC 或 `poteto verify statechart`）。`README.md` 写明要证明的不变量、模型边界假设、覆盖的具体源码文件与 `verified_commit`。只有在确认模型仍准确描述当前代码并通过检验后，才向前推进 `verified_commit`。

## 4. `/guide verify` 的执行流程

根据用户指令上下文按对应动作执行：

- 初始化或新增维护验证项时
  1. 若项目尚无 `verifiers/`，运行本技能自带的 `scripts/verify init <项目根目录>` 生成骨架（若项目已有 `package.json` 或 `Makefile`，经用户同意后可将 `./verifiers/verify run` 挂入常用检查命令）。
  2. 按单文件优先、需要样本文件或辅助脚本时再建子目录的原则，在 `scripts/`、`features/` 或 `formals/` 下创建或原地更新对应条目，不复制时间戳目录。
- 触发验证执行时（如用户输入 `/guide verify` 或要求跑验证）
  1. 运行 `./verifiers/verify run`（涉及沙箱冒烟或模型检验时运行 `--tier all --formal`）执行所有确定性脚本并收集通过/失败结果。
  2. 运行 `./verifiers/verify list features --changed` 与 `./verifiers/verify list formals --changed`（或针对本次任务关联模块运行 `list`），查看受当前变更影响或处于 `stale` 状态的描述性测试与形式化模型。
  3. 对当前环境下可由 Agent 直接验证的功能项或状态模型完成实测取证；对依赖人工界面交互或特定外部环境的功能项，向用户列出简明核对清单。
  4. 汇总汇报确定性脚本结果、形式化检验状态以及待人工确认项；存在未通过门禁时不得将关联任务标为已完成。
