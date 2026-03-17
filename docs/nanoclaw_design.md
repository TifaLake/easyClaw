# NanoClaw 详细设计文档

## 1. 项目概述

NanoClaw 是一个基于 TypeScript 的轻量级 AI 助手框架，核心理念是**"Small enough to understand"** - 代码量小到可以完全理解，通过容器隔离确保安全性。

### 1.1 核心特性
- **容器隔离执行**: 每个 AI Agent 运行在独立的 Linux 容器中
- **多通道支持**: WhatsApp、Telegram、Discord、Slack、Gmail 等
- **群组隔离**: 每个群组有独立的文件系统和记忆
- **定时任务**: 支持 Cron、间隔、一次性任务调度
- **基于文件的 IPC**: 通过文件系统进行容器间通信

---

## 2. 架构设计

### 2.1 整体架构图

```
┌──────────────────────────────────────────────────────────────────────┐
│                        HOST (macOS / Linux)                           │
│                     (Main Node.js Process)                            │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  ┌──────────────────┐                  ┌────────────────────┐        │
│  │ Channels         │─────────────────▶│   SQLite Database  │        │
│  │ (self-register   │◀────────────────│   (messages.db)    │        │
│  │  at startup)     │  store/send      └─────────┬──────────┘        │
│  └──────────────────┘                            │                   │
│                                                   │                   │
│         ┌─────────────────────────────────────────┘                   │
│         │                                                             │
│         ▼                                                             │
│  ┌──────────────────┐    ┌──────────────────┐    ┌───────────────┐   │
│  │  Message Loop    │    │  Scheduler Loop  │    │  IPC Watcher  │   │
│  │  (polls SQLite)  │    │  (checks tasks)  │    │  (file-based) │   │
│  └────────┬─────────┘    └────────┬─────────┘    └───────────────┘   │
│           │                       │                                   │
│           └───────────┬───────────┘                                   │
│                       │ spawns container                              │
│                       ▼                                               │
├──────────────────────────────────────────────────────────────────────┤
│                     CONTAINER (Linux VM)                               │
├──────────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────────────┐    │
│  │                    AGENT RUNNER                               │    │
│  │  Working directory: /workspace/group (mounted from host)       │    │
│  │  Volume mounts:                                                │    │
│  │    • groups/{name}/ → /workspace/group                         │    │
│  │    • groups/global/ → /workspace/global/ (non-main only)       │    │
│  │    • data/sessions/{group}/.claude/ → /home/node/.claude/      │    │
│  └──────────────────────────────────────────────────────────────┘    │
└───────────────────────────────────────────────────────────────────────┘
```

### 2.2 核心模块职责

| 模块 | 文件 | 职责 |
|------|------|------|
| Orchestrator | `src/index.ts` | 主进程，协调所有组件 |
| Channel Registry | `src/channels/registry.ts` | 通道自注册机制 |
| Database | `src/db.ts` | SQLite 数据持久化 |
| Group Queue | `src/group-queue.ts` | 按群组排队，控制并发 |
| Container Runner | `src/container-runner.ts` | 容器生命周期管理 |
| Task Scheduler | `src/task-scheduler.ts` | 定时任务调度 |
| IPC Watcher | `src/ipc.ts` | 文件系统 IPC 监听 |
| Router | `src/router.ts` | 消息路由和格式化 |

---

## 3. 核心代码详解

### 3.1 主流程 (src/index.ts)

```typescript
// ============================================================
// 全局状态管理
// ============================================================
let lastTimestamp = '';           // 最后处理的消息时间戳
let sessions: Record<string, string> = {};  // groupFolder -> sessionId
let registeredGroups: Record<string, RegisteredGroup> = {};  // 已注册群组
let lastAgentTimestamp: Record<string, string> = {};  // 每个群组的最后处理时间
let messageLoopRunning = false;

const channels: Channel[] = [];   // 已连接的通道
const queue = new GroupQueue();   // 群组消息队列

// ============================================================
// 主入口函数
// ============================================================
async function main(): Promise<void> {
  // 1. 确保容器运行时就绪
  ensureContainerSystemRunning();
  
  // 2. 初始化数据库
  initDatabase();
  loadState();
  
  // 3. 启动凭证代理（容器通过它访问 API）
  const proxyServer = await startCredentialProxy(CREDENTIAL_PROXY_PORT, PROXY_BIND_HOST);
  
  // 4. 设置优雅关闭
  setupGracefulShutdown(proxyServer);
  
  // 5. 连接所有已配置的通道
  for (const channelName of getRegisteredChannelNames()) {
    const factory = getChannelFactory(channelName)!;
    const channel = factory(channelOpts);
    if (channel) {
      channels.push(channel);
      await channel.connect();
    }
  }
  
  // 6. 启动子系统
  startSchedulerLoop({...});      // 定时任务调度器
  startIpcWatcher({...});          // IPC 文件监听器
  queue.setProcessMessagesFn(processGroupMessages);
  recoverPendingMessages();        // 恢复未处理消息
  startMessageLoop();              // 主消息循环
}
```

### 3.2 消息循环机制

```typescript
// ============================================================
// 核心消息循环 - 每 2 秒轮询一次数据库
// ============================================================
async function startMessageLoop(): Promise<void> {
  messageLoopRunning = true;
  
  while (true) {
    try {
      // 从数据库获取新消息
      const { messages, newTimestamp } = getNewMessages(
        jids,           // 所有已注册群组的 JID
        lastTimestamp,  // 上次处理的时间戳
        ASSISTANT_NAME  // 助手名称（用于过滤自己的消息）
      );
      
      if (messages.length > 0) {
        // 立即更新游标（防止重复处理）
        lastTimestamp = newTimestamp;
        saveState();
        
        // 按群组分组消息
        const messagesByGroup = groupMessagesByChatJid(messages);
        
        for (const [chatJid, groupMessages] of messagesByGroup) {
          const group = registeredGroups[chatJid];
          if (!group) continue;
          
          // 非主群组需要触发词才能激活
          const needsTrigger = !isMainGroup && group.requiresTrigger !== false;
          if (needsTrigger && !hasTriggerMessage(groupMessages)) {
            continue;  // 没有触发词，跳过处理
          }
          
          // 获取该群组所有待处理消息（包括非触发消息作为上下文）
          const allPending = getMessagesSince(chatJid, lastAgentTimestamp[chatJid] || '');
          const formatted = formatMessages(allPending, TIMEZONE);
          
          // 尝试将消息推送到活跃容器，或启动新容器
          if (queue.sendMessage(chatJid, formatted)) {
            // 成功推送到已运行的容器
            lastAgentTimestamp[chatJid] = getLatestTimestamp(allPending);
          } else {
            // 没有活跃容器，排队等待处理
            queue.enqueueMessageCheck(chatJid);
          }
        }
      }
    } catch (err) {
      logger.error({ err }, 'Error in message loop');
    }
    await sleep(POLL_INTERVAL);  // 默认 2 秒
  }
}
```

### 3.3 群组队列 (src/group-queue.ts)

```typescript
// ============================================================
// GroupQueue - 按群组管理并发，确保每个群组同时只有一个容器
// ============================================================
export class GroupQueue {
  private groups = new Map<string, GroupState>();
  private activeCount = 0;              // 当前活跃容器数
  private waitingGroups: string[] = []; // 等待处理的群组
  private shuttingDown = false;

  interface GroupState {
    active: boolean;           // 是否有活跃容器
    idleWaiting: boolean;      // 容器是否空闲等待
    isTaskContainer: boolean;  // 是否是任务容器
    runningTaskId: string | null;
    pendingMessages: boolean;  // 是否有待处理消息
    pendingTasks: QueuedTask[];
    process: ChildProcess | null;
    containerName: string | null;
    groupFolder: string | null;
    retryCount: number;
  }

  // ----------------------------------------------------------
  // 消息检查入队
  // ----------------------------------------------------------
  enqueueMessageCheck(groupJid: string): void {
    if (this.shuttingDown) return;
    const state = this.getGroup(groupJid);

    // 如果该群组已有活跃容器，标记为有待处理消息
    if (state.active) {
      state.pendingMessages = true;
      return;
    }

    // 如果达到全局并发限制，加入等待队列
    if (this.activeCount >= MAX_CONCURRENT_CONTAINERS) {
      state.pendingMessages = true;
      if (!this.waitingGroups.includes(groupJid)) {
        this.waitingGroups.push(groupJid);
      }
      return;
    }

    // 立即启动容器处理
    this.runForGroup(groupJid, 'messages');
  }

  // ----------------------------------------------------------
  // 向活跃容器发送消息（通过 IPC 文件）
  // ----------------------------------------------------------
  sendMessage(groupJid: string, text: string): boolean {
    const state = this.getGroup(groupJid);
    if (!state.active || !state.groupFolder || state.isTaskContainer) {
      return false;  // 没有活跃容器或容器正在运行任务
    }
    
    // 写入 IPC 文件通知容器
    const inputDir = path.join(DATA_DIR, 'ipc', state.groupFolder, 'input');
    const filename = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}.json`;
    fs.writeFileSync(
      path.join(inputDir, filename),
      JSON.stringify({ type: 'message', text })
    );
    return true;
  }

  // ----------------------------------------------------------
  // 关闭容器输入（发送结束信号）
  // ----------------------------------------------------------
  closeStdin(groupJid: string): void {
    const state = this.getGroup(groupJid);
    if (!state.active || !state.groupFolder) return;
    
    const inputDir = path.join(DATA_DIR, 'ipc', state.groupFolder, 'input');
    fs.writeFileSync(path.join(inputDir, '_close'), '');  // 发送关闭信号
  }
}
```

### 3.4 容器运行器 (src/container-runner.ts)

```typescript
// ============================================================
// Container Runner - 在隔离容器中运行 Agent
// ============================================================

export interface ContainerInput {
  prompt: string;           // 用户输入提示
  sessionId?: string;       // Claude 会话 ID（用于恢复对话）
  groupFolder: string;      // 群组文件夹名称
  chatJid: string;          // 聊天 JID
  isMain: boolean;          // 是否是主群组
  isScheduledTask?: boolean;
  assistantName?: string;
}

export interface ContainerOutput {
  status: 'success' | 'error';
  result: string | null;    // Agent 输出结果
  newSessionId?: string;    // 新的会话 ID
  error?: string;
}

// ----------------------------------------------------------
// 构建卷挂载配置
// ----------------------------------------------------------
function buildVolumeMounts(group: RegisteredGroup, isMain: boolean): VolumeMount[] {
  const mounts: VolumeMount[] = [];
  const projectRoot = process.cwd();
  const groupDir = resolveGroupFolderPath(group.folder);

  if (isMain) {
    // 主群组：项目根目录只读 + 群组目录可写
    mounts.push({
      hostPath: projectRoot,
      containerPath: '/workspace/project',
      readonly: true,
    });
    // 用 /dev/null 覆盖 .env，防止容器读取主机密钥
    mounts.push({
      hostPath: '/dev/null',
      containerPath: '/workspace/project/.env',
      readonly: true,
    });
    mounts.push({
      hostPath: groupDir,
      containerPath: '/workspace/group',
      readonly: false,
    });
  } else {
    // 其他群组：只能访问自己的群组目录
    mounts.push({
      hostPath: groupDir,
      containerPath: '/workspace/group',
      readonly: false,
    });
    // 全局记忆目录（只读）
    const globalDir = path.join(GROUPS_DIR, 'global');
    if (fs.existsSync(globalDir)) {
      mounts.push({
        hostPath: globalDir,
        containerPath: '/workspace/global',
        readonly: true,
      });
    }
  }

  // 每个群组独立的 Claude 会话目录
  const groupSessionsDir = path.join(DATA_DIR, 'sessions', group.folder, '.claude');
  fs.mkdirSync(groupSessionsDir, { recursive: true });
  mounts.push({
    hostPath: groupSessionsDir,
    containerPath: '/home/node/.claude',
    readonly: false,
  });

  // 群组独立的 IPC 目录
  const groupIpcDir = resolveGroupIpcPath(group.folder);
  fs.mkdirSync(path.join(groupIpcDir, 'messages'), { recursive: true });
  fs.mkdirSync(path.join(groupIpcDir, 'tasks'), { recursive: true });
  fs.mkdirSync(path.join(groupIpcDir, 'input'), { recursive: true });
  mounts.push({
    hostPath: groupIpcDir,
    containerPath: '/workspace/ipc',
    readonly: false,
  });

  return mounts;
}

// ----------------------------------------------------------
// 运行容器 Agent
// ----------------------------------------------------------
export async function runContainerAgent(
  group: RegisteredGroup,
  input: ContainerInput,
  onProcess: (proc: ChildProcess, containerName: string) => void,
  onOutput?: (output: ContainerOutput) => Promise<void>,
): Promise<ContainerOutput> {
  const mounts = buildVolumeMounts(group, input.isMain);
  const containerName = `nanoclaw-${safeName}-${Date.now()}`;
  const containerArgs = buildContainerArgs(mounts, containerName);

  return new Promise((resolve) => {
    // 启动容器
    const container = spawn(CONTAINER_RUNTIME_BIN, containerArgs, {
      stdio: ['pipe', 'pipe', 'pipe'],
    });

    // 写入输入并关闭 stdin
    container.stdin.write(JSON.stringify(input));
    container.stdin.end();

    // 流式输出解析
    let parseBuffer = '';
    container.stdout.on('data', (data) => {
      const chunk = data.toString();
      parseBuffer += chunk;
      
      // 解析输出标记
      while ((startIdx = parseBuffer.indexOf(OUTPUT_START_MARKER)) !== -1) {
        const endIdx = parseBuffer.indexOf(OUTPUT_END_MARKER, startIdx);
        if (endIdx === -1) break;
        
        const jsonStr = parseBuffer.slice(startIdx + OUTPUT_START_MARKER.length, endIdx);
        parseBuffer = parseBuffer.slice(endIdx + OUTPUT_END_MARKER.length);
        
        try {
          const parsed: ContainerOutput = JSON.parse(jsonStr);
          if (onOutput) {
            outputChain = outputChain.then(() => onOutput(parsed));
          }
        } catch (err) {
          logger.warn({ err }, 'Failed to parse streamed output');
        }
      }
    });

    // 超时处理
    const timeoutMs = Math.max(configTimeout, IDLE_TIMEOUT + 30_000);
    let timeout = setTimeout(() => {
      timedOut = true;
      exec(stopContainer(containerName), { timeout: 15000 }, (err) => {
        if (err) container.kill('SIGKILL');
      });
    }, timeoutMs);

    // 容器结束处理
    container.on('close', (code) => {
      clearTimeout(timeout);
      // ... 解析最终输出，写入日志
      resolve(output);
    });
  });
}
```

### 3.5 数据库层 (src/db.ts)

```typescript
// ============================================================
// SQLite 数据库 - 使用 better-sqlite3 同步 API
// ============================================================

// 数据库表结构
const SCHEMA = `
  CREATE TABLE IF NOT EXISTS chats (
    jid TEXT PRIMARY KEY,
    name TEXT,
    last_message_time TEXT,
    channel TEXT,
    is_group INTEGER DEFAULT 0
  );
  
  CREATE TABLE IF NOT EXISTS messages (
    id TEXT,
    chat_jid TEXT,
    sender TEXT,
    sender_name TEXT,
    content TEXT,
    timestamp TEXT,
    is_from_me INTEGER,
    is_bot_message INTEGER DEFAULT 0,
    PRIMARY KEY (id, chat_jid)
  );
  CREATE INDEX IF NOT EXISTS idx_timestamp ON messages(timestamp);

  CREATE TABLE IF NOT EXISTS scheduled_tasks (
    id TEXT PRIMARY KEY,
    group_folder TEXT NOT NULL,
    chat_jid TEXT NOT NULL,
    prompt TEXT NOT NULL,
    schedule_type TEXT NOT NULL,  -- 'cron', 'interval', 'once'
    schedule_value TEXT NOT NULL,
    next_run TEXT,
    last_run TEXT,
    last_result TEXT,
    status TEXT DEFAULT 'active',
    created_at TEXT NOT NULL
  );

  CREATE TABLE IF NOT EXISTS router_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
  );
  
  CREATE TABLE IF NOT EXISTS sessions (
    group_folder TEXT PRIMARY KEY,
    session_id TEXT NOT NULL
  );
  
  CREATE TABLE IF NOT EXISTS registered_groups (
    jid TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    folder TEXT NOT NULL UNIQUE,
    trigger_pattern TEXT NOT NULL,
    added_at TEXT NOT NULL,
    container_config TEXT,
    requires_trigger INTEGER DEFAULT 1,
    is_main INTEGER DEFAULT 0
  );
`;

// ----------------------------------------------------------
// 获取新消息（轮询使用）
// ----------------------------------------------------------
export function getNewMessages(
  jids: string[],
  lastTimestamp: string,
  botPrefix: string,
  limit: number = 200,
): { messages: NewMessage[]; newTimestamp: string } {
  const placeholders = jids.map(() => '?').join(',');
  
  // 子查询取最新 N 条，外层再按时间排序
  const sql = `
    SELECT * FROM (
      SELECT id, chat_jid, sender, sender_name, content, timestamp, is_from_me
      FROM messages
      WHERE timestamp > ? AND chat_jid IN (${placeholders})
        AND is_bot_message = 0 AND content NOT LIKE ?
        AND content != '' AND content IS NOT NULL
      ORDER BY timestamp DESC
      LIMIT ?
    ) ORDER BY timestamp
  `;

  const rows = db.prepare(sql).all(lastTimestamp, ...jids, `${botPrefix}:%`, limit);
  
  let newTimestamp = lastTimestamp;
  for (const row of rows) {
    if (row.timestamp > newTimestamp) newTimestamp = row.timestamp;
  }

  return { messages: rows as NewMessage[], newTimestamp };
}

// ----------------------------------------------------------
// 获取某个群组自指定时间以来的消息
// ----------------------------------------------------------
export function getMessagesSince(
  chatJid: string,
  sinceTimestamp: string,
  botPrefix: string,
  limit: number = 200,
): NewMessage[] {
  const sql = `
    SELECT * FROM (
      SELECT id, chat_jid, sender, sender_name, content, timestamp, is_from_me
      FROM messages
      WHERE chat_jid = ? AND timestamp > ?
        AND is_bot_message = 0 AND content NOT LIKE ?
        AND content != '' AND content IS NOT NULL
      ORDER BY timestamp DESC
      LIMIT ?
    ) ORDER BY timestamp
  `;
  return db.prepare(sql).all(chatJid, sinceTimestamp, `${botPrefix}:%`, limit);
}
```

### 3.6 定时任务调度器 (src/task-scheduler.ts)

```typescript
// ============================================================
// 定时任务调度器 - 独立轮询，不依赖主消息循环
// ============================================================

export function startSchedulerLoop(deps: SchedulerDependencies): void {
  if (schedulerRunning) return;
  schedulerRunning = true;
  
  const loop = async () => {
    try {
      // 获取到期的任务
      const dueTasks = getDueTasks();
      
      for (const task of dueTasks) {
        // 重新检查任务状态（可能已被暂停）
        const currentTask = getTaskById(task.id);
        if (!currentTask || currentTask.status !== 'active') continue;
        
        // 将任务加入队列
        deps.queue.enqueueTask(currentTask.chat_jid, currentTask.id, () =>
          runTask(currentTask, deps)
        );
      }
    } catch (err) {
      logger.error({ err }, 'Error in scheduler loop');
    }
    setTimeout(loop, SCHEDULER_POLL_INTERVAL);  // 默认 60 秒
  };

  loop();
}

// ----------------------------------------------------------
// 计算下次执行时间
// ----------------------------------------------------------
export function computeNextRun(task: ScheduledTask): string | null {
  if (task.schedule_type === 'once') return null;

  if (task.schedule_type === 'cron') {
    const interval = CronExpressionParser.parse(task.schedule_value, { tz: TIMEZONE });
    return interval.next().toISOString();
  }

  if (task.schedule_type === 'interval') {
    const ms = parseInt(task.schedule_value, 10);
    // 锚定到计划时间而非当前时间，防止累积漂移
    let next = new Date(task.next_run!).getTime() + ms;
    while (next <= Date.now()) {
      next += ms;
    }
    return new Date(next).toISOString();
  }

  return null;
}
```

### 3.7 IPC 系统 (src/ipc.ts)

```typescript
// ============================================================
// IPC Watcher - 通过文件系统实现容器与主进程通信
// ============================================================

export interface IpcDeps {
  sendMessage: (jid: string, text: string) => Promise<void>;
  registeredGroups: () => Record<string, RegisteredGroup>;
  registerGroup: (jid: string, group: RegisteredGroup) => void;
  syncGroups: (force: boolean) => Promise<void>;
  getAvailableGroups: () => AvailableGroup[];
  writeGroupsSnapshot: (...) => void;
}

export function startIpcWatcher(deps: IpcDeps): void {
  const ipcBaseDir = path.join(DATA_DIR, 'ipc');
  fs.mkdirSync(ipcBaseDir, { recursive: true });

  const processIpcFiles = async () => {
    // 扫描所有群组的 IPC 目录
    const groupFolders = fs.readdirSync(ipcBaseDir).filter(f => {
      return fs.statSync(path.join(ipcBaseDir, f)).isDirectory() && f !== 'errors';
    });

    for (const sourceGroup of groupFolders) {
      const messagesDir = path.join(ipcBaseDir, sourceGroup, 'messages');
      const tasksDir = path.join(ipcBaseDir, sourceGroup, 'tasks');

      // 处理消息文件
      if (fs.existsSync(messagesDir)) {
        const messageFiles = fs.readdirSync(messagesDir).filter(f => f.endsWith('.json'));
        for (const file of messageFiles) {
          const data = JSON.parse(fs.readFileSync(filePath, 'utf-8'));
          if (data.type === 'message' && data.chatJid && data.text) {
            // 权限检查：非主群组只能向自己的群组发送消息
            const targetGroup = registeredGroups[data.chatJid];
            if (isMain || (targetGroup && targetGroup.folder === sourceGroup)) {
              await deps.sendMessage(data.chatJid, data.text);
            }
          }
          fs.unlinkSync(filePath);  // 处理后删除
        }
      }

      // 处理任务文件（schedule_task, pause_task 等）
      if (fs.existsSync(tasksDir)) {
        const taskFiles = fs.readdirSync(tasksDir).filter(f => f.endsWith('.json'));
        for (const file of taskFiles) {
          const data = JSON.parse(fs.readFileSync(filePath, 'utf-8'));
          await processTaskIpc(data, sourceGroup, isMain, deps);
          fs.unlinkSync(filePath);
        }
      }
    }

    setTimeout(processIpcFiles, IPC_POLL_INTERVAL);  // 默认 1 秒
  };

  processIpcFiles();
}
```

---

## 4. 设计理念

### 4.1 "Small enough to understand"
- 核心代码仅约 2000 行 TypeScript
- 单一进程 + 容器执行模型
- 无微服务架构，易于理解和修改

### 4.2 "Secure by isolation"
- Agent 运行在 Linux 容器中，而非仅靠应用层权限检查
- 每个群组有独立的文件系统挂载
- 容器只能访问显式挂载的目录
- 容器内运行的 Bash 命令不会影响主机

### 4.3 "AI-native"
- 无安装向导，Claude Code 引导设置
- 无监控面板，直接询问 Claude
- 无调试工具，描述问题让 Claude 修复

### 4.4 "Skills over features"
- 不通过 PR 添加新功能
- 新功能作为 Claude Code skill 提交
- 用户通过 `/add-telegram` 等命令按需添加

---

## 5. 安全设计

### 5.1 容器安全
| 安全措施 | 实现 |
|---------|------|
| 文件系统隔离 | 只挂载必要的目录 |
| 非 root 用户 | 容器以 `node` 用户 (uid 1000) 运行 |
| 环境变量保护 | `.env` 被 `/dev/null` 覆盖 |
| API 凭证代理 | 容器通过代理访问 API，不直接接触密钥 |

### 5.2 权限控制
- **主群组特权**: 只有主群组可以注册新群组、管理全局记忆
- **触发词**: 非主群组需要触发词才能激活
- **发送者白名单**: 可以配置允许发送消息的用户列表

---

## 6. 技术栈

| 组件 | 技术 | 用途 |
|------|------|------|
| 运行时 | Node.js 20+ | 主进程 |
| 语言 | TypeScript | 类型安全 |
| 数据库 | SQLite (better-sqlite3) | 数据持久化 |
| 容器 | Docker / Apple Container | Agent 隔离执行 |
| Agent SDK | @anthropic-ai/claude-agent-sdk | Claude 集成 |
| 日志 | Pino | 结构化日志 |

---

## 7. 代码统计

```
Language    Files    Lines    Code    Comments    Blanks
TypeScript     34     ~8000    ~6000      ~1000      ~1000
```

核心逻辑约 6000 行代码，测试约 2000 行。
