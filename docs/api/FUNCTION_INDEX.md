# MiniClaw Function Index

完整的函数索引，按模块分类。

---

## core/database.py

### Classes

#### `Message` (dataclass)
- `to_dict() -> Dict[str, Any]`

#### `Session` (dataclass)

#### `ScheduledTask` (dataclass)

#### `Database`
- `__init__(db_path: str = "data/miniclaw.db")`
- `save_message(msg: Message) -> None`
- `get_recent_messages(channel: str, chat_id: str, limit: int = 50) -> List[Message]`
- `get_messages_since(channel: str, chat_id: str, since: datetime, limit: int = 100) -> List[Message]`
- `get_or_create_session(channel: str, chat_id: str, name: str = "") -> Session`
- `get_session(session_id: str) -> Optional[Session]`
- `list_active_sessions() -> List[Session]`
- `update_session_config(session_id: str, config: Dict) -> None`
- `schedule_task(session_id: str, prompt: str, run_at: datetime) -> str`
- `get_pending_tasks() -> List[Dict]`
- `mark_task_completed(task_id: str, result: str) -> None`
- `log_model_usage(session_id: str, model: str, provider: str, input_tokens: int, output_tokens: int) -> None`
- `get_session_stats(session_id: str) -> Dict`

---

## core/agent.py

### Classes

#### `AgentOrchestrator`
- `__init__(config: Dict[str, Any])`
- `async run() -> None`
- `async _handle_message(msg: Dict[str, Any]) -> str`
- `_format_context(messages: List[Message]) -> List[Dict]`
- `_get_model_config(provider: str) -> Dict[str, Any]`
- `async _scheduler_loop() -> None`

---

## core/providers.py

### Classes

#### `ToolCall` (dataclass)

#### `LLMResponse` (dataclass)
- `has_tool_calls() -> bool`

#### `BaseProvider` (abstract)
- `__init__(api_key: str, api_base: Optional[str] = None, **kwargs)`
- `async chat(messages: List[Dict], model: str, tools: Optional[List[Dict]] = None, **kwargs) -> LLMResponse`
- `_default_base() -> str`

#### `AnthropicProvider`
- `async chat(messages, model, tools=None, temperature=0.7, max_tokens=4096) -> LLMResponse`

#### `OpenAIProvider`
- `async chat(messages, model, tools=None, temperature=0.7, max_tokens=4096) -> LLMResponse`

#### `DeepSeekProvider` (extends OpenAIProvider)

#### `OpenRouterProvider` (extends OpenAIProvider)

#### `SiliconFlowProvider` (extends OpenAIProvider)

#### `ProviderManager`
- `__init__()`
- `register_provider(name: str, api_key: str, api_base: Optional[str] = None, **kwargs) -> BaseProvider`
- `get_provider(name: str) -> Optional[BaseProvider]`
- `get_or_create_provider(name: str, **config) -> BaseProvider`
- `list_providers() -> List[str]`
- `list_configured() -> List[str]`
- `detect_provider_from_model(model: str) -> Optional[str]`
- `async chat_with_fallback(messages: List[Dict], model: str, providers: List[str], **kwargs) -> LLMResponse`

---

## core/container.py

### Classes

#### `ContainerManager`
- `__init__(workspace: Path, image: str = "miniclaw-agent:latest")`
- `ensure_image() -> bool`
- `cleanup_orphans() -> int`
- `async run_agent(session_id: str, prompt: str, context_messages: list, model_config: Dict[str, Any], media_files: Optional[List[Dict]] = None, timeout: int = 300) -> Dict[str, Any]`
- `_prepare_session_workspace(session_id: str) -> Path`
- `_build_container_input(session_id: str, prompt: str, context: list, model_config: Dict, media_files: List[Dict]) -> Dict`
- `_parse_container_output(logs: str) -> Dict[str, Any]`

---

## container/runner.py

### Classes

#### `ToolRegistry`
- `__init__(workspace: Path)`
- `list_tools() -> List[Dict]`
- `execute(name: str, params: Dict) -> str`
- `_resolve_path(path: str) -> Path`
- `_read_file(path: str) -> str`
- `_write_file(path: str, content: str) -> str`
- `_list_dir(path: str) -> str`
- `_search_duckduckgo(query: str) -> str`

#### `ContainerAgent`
- `__init__()`
- `run(input_data: Dict) -> Dict`
- `_process_media_files() -> str`
- `_transcribe_audio(audio_path: Path) -> str`
- `_load_memory() -> str`
- `_build_system_prompt(memory: str) -> str`
- `_build_messages(context: List[Dict], prompt: str, system: str) -> List[Dict]`
- `_build_content_with_media(prompt: str) -> Union[str, List[Dict]]`
- `_call_anthropic(messages: List[Dict]) -> Dict`
- `_call_openai_compatible(messages: List[Dict]) -> Dict`

### Functions
- `main()`

---

## core/memory.py

### Classes

#### `MemoryConsolidator`
- `__init__(db: Database, workspace: Path, provider_manager, threshold_tokens: int = 30000, summary_model: str = "claude-3-5-sonnet-20241022")`
- `async maybe_consolidate(session: Session) -> bool`
- `_get_unconsolidated_messages(session: Session) -> List[Message]`
- `async _generate_summary(session: Session, messages: List[Message]) -> Optional[str]`
- `_save_summary(session: Session, summary: str) -> None`

#### `SimpleMemoryManager`
- `__init__(db: Database, workspace: Path)`
- `add_memory(session_id: str, content: str, importance: str = "normal") -> None`
- `get_memories(session_id: str, min_importance: str = "low") -> List[Dict]`
- `search_memories(session_id: str, query: str) -> List[Dict]`

---

## core/heartbeat.py

### Classes

#### `HeartbeatTask`
- `__init__(name: str, interval_minutes: int, prompt_template: str)`
- `should_run() -> bool`
- `mark_run() -> None`

#### `HeartbeatService`
- `__init__(agent, check_interval: int = 60)`
- `add_task(task: HeartbeatTask) -> None`
- `remove_task(name: str) -> None`
- `start() -> None`
- `stop() -> None`
- `async _check_and_run_tasks() -> None`
- `async _run_task(task: HeartbeatTask) -> None`

#### `SimpleReminderService`
- `__init__(db, send_callback: Callable[[str, str], Any])`
- `async check_reminders() -> int`

---

## core/transcription.py

### Classes

#### `TranscriptionProvider` (abstract)
- `transcribe(audio_path: str, language: Optional[str] = None) -> Optional[str]`

#### `OpenAIWhisperProvider`
- `__init__(api_key: str, api_base: Optional[str] = None)`
- `transcribe(audio_path: str, language: Optional[str] = None) -> Optional[str]`

#### `GroqWhisperProvider`
- `__init__(api_key: str, api_base: str = "https://api.groq.com/openai/v1")`
- `transcribe(audio_path: str, language: Optional[str] = None) -> Optional[str]`

#### `LocalWhisperProvider`
- `__init__(model_size: str = "base")`
- `transcribe(audio_path: str, language: Optional[str] = None) -> Optional[str]`

#### `TranscriptionManager`
- `__init__()`
- `add_provider(name: str, provider: TranscriptionProvider) -> None`
- `set_default_provider(name: str) -> None`
- `transcribe(audio_path: str, provider: Optional[str] = None, language: Optional[str] = None) -> Optional[str]`

### Functions
- `setup_transcription(config: Dict) -> TranscriptionManager`

---

## core/mcp.py

### Classes

#### `MCPTool` (dataclass)
- `to_dict() -> Dict`

#### `MCPServer`
- `__init__(name: str, transport: str, **kwargs)`
- `async connect() -> bool`
- `async disconnect() -> None`
- `async get_tools() -> List[MCPTool]`
- `async execute_tool(name: str, params: Dict) -> Any`

#### `MCPManager`
- `__init__()`
- `add_server(name: str, transport: str, **config) -> MCPServer`
- `remove_server(name: str) -> None`
- `list_servers() -> List[str]`
- `async get_all_tools() -> List[MCPTool]`
- `async execute_tool(server_name: str, tool_name: str, params: Dict) -> Any`

---

## core/subagent.py

### Classes

#### `SubagentTask` (dataclass)

#### `Subagent`
- `__init__(db: Database, provider_manager)`
- `async execute_task(task: SubagentTask) -> str`

#### `SubagentManager`
- `__init__(db: Database, provider_manager)`
- `spawn_task(session_id: str, prompt: str, parent_message_id: Optional[str] = None, timeout: int = 300, depends_on: Optional[str] = None) -> str`
- `get_task_status(task_id: str) -> Optional[Dict]`
- `cancel_task(task_id: str) -> bool`
- `list_session_tasks(session_id: str) -> List[Dict]`
- `async execute_parallel(task_ids: List[str]) -> List[str]`
- `async execute_sequential(task_ids: List[str]) -> List[str]`

---

## channels/base.py

### Classes

#### `BaseChannel` (abstract)
- `__init__(config: Dict[str, Any])`
- `abstract async start(on_message: Callable[[Dict], Awaitable[str]]) -> None`
- `abstract async send_message(chat_id: str, content: str) -> bool`
- `is_group_allowed(group_name: str) -> bool`
- `is_user_allowed(user_id: str) -> bool`

---

## channels/wechat.py

### Classes

#### `WeChatChannel` (extends BaseChannel)
- `__init__(config: Dict[str, Any])`
- `async start(on_message: Callable) -> None`
- `async send_message(chat_id: str, content: str) -> bool`
- `_login()`
- `_register_handlers()`
- `async _handle_message(msg: Dict, is_group: bool) -> None`
- `async _handle_media(msg: Dict, is_group: bool, media_type: str) -> None`

### Functions
- `_import_itchat()`

---

## channels/telegram.py

### Classes

#### `TelegramChannel` (extends BaseChannel)
- `__init__(config: Dict[str, Any])`
- `async start(on_message: Callable) -> None`
- `async send_message(chat_id: str, content: str) -> bool`
- `async _handle_message(update, context) -> None`
- `async _handle_photo(update, context) -> None`
- `async _handle_voice(update, context) -> None`

### Functions
- `_import_telegram()`

---

## channels/feishu.py

### Classes

#### `FeishuChannel` (extends BaseChannel)
- `__init__(config: Dict[str, Any])`
- `async start(on_message: Callable) -> None`
- `async send_message(chat_id: str, content: str) -> bool`
- `async _get_bot_info()`
- `async _handle_event(data) -> None`
- `async _download_image(image_key: str, msg_id: str) -> str`
- `async _download_audio(file_key: str, msg_id: str) -> str`

### Functions
- `_import_lark()`

---

## Statistics

- **Total Modules**: 12
- **Total Classes**: 30+
- **Total Functions/Methods**: 150+
- **Lines of Documentation**: 5000+
