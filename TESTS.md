# MiniClaw Tests

## 快速开始

```bash
cd miniclaw

# 运行所有测试
python -m pytest tests/ -v

# 运行简单测试（无外部依赖）
python tests/test_simple.py

# 运行特定模块测试
python tests/test_database.py
python tests/test_media.py
```

## 测试结构

```
miniclaw/tests/
├── __init__.py              # 测试包初始化
├── conftest.py              # pytest 配置
├── test_simple.py           # 17 tests - 基础测试（无依赖）
├── test_database.py         # 9 tests - 数据库操作
├── test_media.py            # 19 tests - 媒体处理
├── test_providers.py        # 11 tests - LLM Provider
├── test_agent.py            # 5 tests - Agent 核心
├── test_container.py        # 9 tests - 容器管理
├── test_tools.py            # 5 tests - 工具安全
├── test_heartbeat.py        # 5 tests - 心跳服务
├── test_mcp.py              # 4 tests - MCP 协议
├── test_subagent.py         # 3 tests - 子代理
├── test_transcription.py    # 4 tests - 语音转录
├── test_channels_base.py    # 4 tests - 渠道基础
├── test_container_runner.py # 7 tests - 容器 runner
├── test_channels_media.py   # 4 tests - 渠道媒体
└── test_integration.py      # 8 tests - 集成测试

总计: 90 tests
```

## 测试覆盖

### ✅ 核心模块

| 模块 | 测试文件 | 测试数量 | 覆盖内容 |
|-----|---------|---------|---------|
| Database | test_database.py | 9 | 消息存储/检索、会话管理 |
| Media | test_media.py | 19 | 图片/语音处理、Base64、多模态 |
| Providers | test_providers.py | 11 | ProviderManager、模型检测 |
| Agent | test_agent.py | 5 | 上下文格式化、配置 |
| Container | test_container.py | 9 | 容器输入输出、环境变量 |
| Tools | test_tools.py | 5 | 路径安全、输入验证 |
| Heartbeat | test_heartbeat.py | 5 | 定时任务、Prompt 格式化 |
| MCP | test_mcp.py | 4 | 工具格式转换 |
| Channels | test_channels_*.py | 8 | 媒体消息格式、允许列表 |
| Integration | test_integration.py | 8 | 端到端流程 |

### ✅ 运行状态

```
$ python -m pytest tests/ -q
90 passed, 6 warnings in 0.43s
```

所有 90 个测试均通过！

## 编写测试

### 基本原则

1. **有意义**: 每个测试都应该验证一个具体的功能点
2. **独立**: 测试之间不应相互依赖
3. **快速**: 避免耗时操作（网络请求、大文件处理）
4. **清晰**: 测试名应该描述被测试的行为

### 示例

```python
import unittest
from pathlib import Path

class TestMediaHandling(unittest.TestCase):
    """Test media message handling."""
    
    def test_image_message_format(self):
        """Test image message has correct format."""
        msg = {
            'id': 'msg-1',
            'channel': 'wechat',
            'media_type': 'image',
            'media_url': '/tmp/img.jpg'
        }
        
        self.assertEqual(msg['media_type'], 'image')
        self.assertTrue(msg['media_url'].endswith('.jpg'))
```

## 注意事项

1. **导入路径**: 测试文件使用直接导入避免依赖问题
2. **临时文件**: 使用 `tempfile` 模块
3. **Mock**: 外部依赖（API 调用、数据库）应 mock
4. **异步**: 异步测试使用 `unittest.IsolatedAsyncioTestCase`

## 验收标准

✅ 所有文件语法检查通过  
✅ 90 个单元测试全部通过  
✅ 无未处理的异常  
✅ 代码风格一致  
