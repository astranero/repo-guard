---
title: "Agent File (.af): The Open Standard for AI Agent Portability & Collaboration"
type: source
created: "2026-07-29T08:46:58.374944"
source: "https://www.decisioncrafters.com/agent-file-af-open-standard-ai-agent-portability-collaboration/"
word_count: 1517
tags: [research-source, web]
anchor_id: "d7f42c107"
---
## Agent File (.af): The Revolutionary Open Standard That's Transforming AI Agent Portability and Collaboration

The AI agent ecosystem is experiencing explosive growth, but there's been a critical missing piece: a standardized way to share, version, and deploy stateful AI agents across different frameworks. Enter **Agent File (.af)** - an open file format that's revolutionizing how we serialize, share, and collaborate on AI agents with persistent memory and behavior.

Developed by the team behind [Letta](https://letta.com/?ref=decisioncrafters.com) (formerly MemGPT), Agent File addresses one of the most pressing challenges in AI development: agent portability. With nearly 1,000 GitHub stars and growing adoption, this format is quickly becoming the standard for stateful agent serialization.

![Image 1: Agent File (.af) - Open standard file format for stateful agents](https://github.com/letta-ai/agent-file/raw/main/assets/agentfile.png)
## 🎯 What Makes Agent File Revolutionary?

Unlike traditional AI models that are stateless, modern AI agents maintain persistent memory, custom tools, and evolving behavior patterns. Agent File solves four critical problems:

*   **🔄 Portability**: Move agents seamlessly between systems and deployment environments
*   **🤝 Collaboration**: Share sophisticated agents with other developers and the community
*   **💾 Preservation**: Archive complete agent configurations to preserve your work
*   **📝 Versioning**: Track changes to agents over time through a standardized format

## 🧠 Understanding Agent File Architecture

An `.af` file is essentially a complete snapshot of a stateful agent, containing everything needed to recreate the exact same agent behavior:

| Component | Description |
| --- | --- |
| Model Configuration | Context window limit, model name, embedding model settings |
| Message History | Complete chat history with context window indicators |
| System Prompt | Initial instructions defining agent behavior |
| Memory Blocks | In-context memory for personality, user info, etc. |
| Tool Rules | Definitions of tool sequencing and constraints |
| Environment Variables | Configuration values for tool execution |
| Tools | Complete tool definitions with source code and JSON schema |

## 🚀 Getting Started: Your First Agent File

The easiest way to understand Agent File is to work with existing examples. The project provides several ready-to-use agents that demonstrate different capabilities:

### 1. Download Example Agents

Here are some powerful agents you can download and use immediately:

*   **🧠 MemGPT Agent**: Features infinite context through memory management

[Download Empty Agent](https://letta-agent-files.s3.us-east-1.amazonaws.com/memgpt_agent.af?ref=decisioncrafters.com) | [Download Pre-filled Agent](https://letta-agent-files.s3.us-east-1.amazonaws.com/memgpt_agent_with_convo.af?ref=decisioncrafters.com)
*   **📚 Deep Research Agent**: Conducts iterative research with planning and search tools

[Download Research Agent](https://letta-agent-files.s3.us-east-1.amazonaws.com/deep_research_agent.af?ref=decisioncrafters.com)
*   **🧑‍💼 Customer Support Agent**: Handles order management with memory

[Download Support Agent](https://letta-agent-files.s3.us-east-1.amazonaws.com/customer_service.af?ref=decisioncrafters.com)

### 2. Setting Up Letta

To work with Agent Files, you'll need a Letta server. You have several options:

```
# Option 1: Docker (Recommended for development)
docker run -d -p 8283:8283 lettaai/letta

# Option 2: Install Letta Desktop
# Download from https://docs.letta.com/quickstart/desktop

# Option 3: Use Letta Cloud
# Sign up at https://docs.letta.com/quickstart/cloud
```

## 💻 Importing and Exporting Agents

### Importing Agents via API

Once you have a Letta server running, you can import `.af` files using various methods:

#### Python SDK

```
# Install SDK
pip install letta-client

from letta_client import Letta

# Connect to your Letta server
client = Letta(base_url="http://localhost:8283")

# Import an agent file
agent_state = client.agents.import_agent_serialized(
    file=open("/path/to/agent/file.af", "rb")
)

print(f"Imported agent: {agent_state.id}")
```

#### Node.js/TypeScript SDK

```
// Install SDK
npm install @letta-ai/letta-client

import { LettaClient } from '@letta-ai/letta-client'
import { readFileSync } from 'fs';
import { Blob } from 'buffer';

// Connect to your Letta server
const client = new LettaClient({ baseUrl: "http://localhost:8283" });

// Import your .af file
const file = new Blob([readFileSync('/path/to/agent/file.af')])
const agentState = await client.agents.importAgentSerialized(file, {})

console.log(`Imported agent: ${agentState.id}`);
```

#### cURL

```
# Direct HTTP API call
curl -X POST "http://localhost:8283/v1/agents/import" \
     -F "file=/path/to/agent/file.af"
```

### Exporting Your Own Agents

Creating your own `.af` files is equally straightforward:

#### Python Export

```
from letta_client import Letta

client = Letta(base_url="http://localhost:8283")

# Export an existing agent
schema = client.agents.export_agent_serialized(agent_id="")

# Save to file
with open("my_agent.af", "wb") as f:
    f.write(schema)
```

#### Visual Export via ADE

The Agent Development Environment (ADE) provides a user-friendly interface for exporting agents:

![Image 2: Exporting agents via ADE interface](https://github.com/letta-ai/agent-file/raw/main/assets/export_demo.gif)
## 🔧 Advanced Implementation Patterns

### Creating Custom Agent Templates

You can create standardized agent templates for your organization:

```
from letta_client import Letta

def create_company_support_agent(client, company_name, support_email):
    """Create a standardized customer support agent template"""
    
    # Define custom system prompt
    system_prompt = f"""
    You are a helpful customer support agent for {company_name}.
    Always be polite, professional, and helpful.
    If you cannot resolve an issue, escalate to {support_email}.
    """
    
    # Create agent with custom configuration
    agent = client.agents.create(
        name=f"{company_name}_Support_Agent",
        system_prompt=system_prompt,
        # Add custom tools, memory blocks, etc.
    )
    
    # Export as template
    template = client.agents.export_agent_serialized(agent.id)
    
    with open(f"{company_name.lower()}_support_template.af", "wb") as f:
        f.write(template)
    
    return agent
```

### Version Control Integration

Agent Files work seamlessly with Git for version control:

```
# Track agent evolution
git add my_research_agent_v1.af
git commit -m "Initial research agent with basic search capabilities"

# After improvements
git add my_research_agent_v2.af
git commit -m "Added advanced reasoning and citation tools"

# Compare versions
git diff my_research_agent_v1.af my_research_agent_v2.af
```

## 🔒 Security and Best Practices

### Handling Secrets

Agent Files automatically handle secrets securely:

*   When exporting agents with secrets, sensitive values are set to `null`
*   Recipients must configure their own API keys and credentials
*   This prevents accidental exposure of sensitive information

### Validation and Testing

```
def validate_agent_file(af_path):
    """Validate an agent file before deployment"""
    
    client = Letta(base_url="http://localhost:8283")
    
    try:
        # Import in test mode
        agent = client.agents.import_agent_serialized(
            file=open(af_path, "rb")
        )
        
        # Run basic functionality tests
        response = client.agents.send_message(
            agent_id=agent.id,
            message="Hello, please introduce yourself"
        )
        
        print(f"Agent validation successful: {response}")
        return True
        
    except Exception as e:
        print(f"Agent validation failed: {e}")
        return False
```

## 🌐 Building Cross-Framework Compatibility

While Agent File originated with Letta, the format is designed for broader adoption. Here's how other frameworks can implement support:

### Core Integration Steps

1.   **Schema Parsing**: Parse the Agent File JSON schema
2.   **State Mapping**: Map Agent File components to your framework's equivalents
3.   **Tool Translation**: Convert tool definitions to your framework's format
4.   **Memory Adaptation**: Adapt memory blocks to your memory system
5.   **Export Implementation**: Create export functionality for your agents

### Example Integration Pseudocode

```
class AgentFileAdapter:
    def import_agent_file(self, af_path):
        """Import .af file into our framework"""
        
        with open(af_path, 'r') as f:
            af_data = json.load(f)
        
        # Map components
        agent_config = {
            'model': af_data['llm_config']['model'],
            'system_prompt': af_data['system'],
            'tools': self.convert_tools(af_data['tools']),
            'memory': self.convert_memory(af_data['memory']),
            'messages': af_data['messages']
        }
        
        return self.create_agent(agent_config)
    
    def export_to_agent_file(self, agent_id):
        """Export our agent to .af format"""
        
        agent = self.get_agent(agent_id)
        
        af_data = {
            'llm_config': {'model': agent.model},
            'system': agent.system_prompt,
            'tools': self.convert_to_af_tools(agent.tools),
            'memory': self.convert_to_af_memory(agent.memory),
            'messages': agent.message_history
        }
        
        return json.dumps(af_data, indent=2)
```

## 🚀 Real-World Use Cases

### 1. AI Development Teams

Development teams use Agent Files to:

*   Share specialized agents across team members
*   Maintain agent libraries for different use cases
*   Version control agent improvements
*   Deploy agents across development, staging, and production environments

### 2. AI Research

Researchers leverage Agent Files for:

*   Reproducible experiments with consistent agent states
*   Sharing research agents with the community
*   Comparing agent performance across different configurations
*   Building upon existing agent research

### 3. Enterprise Deployment

Enterprises use Agent Files to:

*   Standardize agent configurations across departments
*   Backup and restore critical agent configurations
*   Migrate agents between different infrastructure setups
*   Maintain compliance through agent versioning

## 🔮 The Future of Agent File

The Agent File roadmap includes exciting developments:

*   **MCP Server Support**: Integration with Model Context Protocol servers
*   **Archival Memory**: Support for long-term memory passages
*   **Data Sources**: Include file attachments and data sources
*   **Migration Tools**: Automatic migration between schema versions
*   **Multi-Agent Files**: Support for agent teams and workflows
*   **Framework Converters**: Tools to convert between different agent frameworks

## 🤝 Contributing to the Agent File Ecosystem

The Agent File community welcomes contributions:

Contribute your own `.af` files to the community repository by opening a pull request with your agent and usage instructions.

### Join the Discussion

Connect with other developers in the [Letta Discord server](https://discord.gg/letta?ref=decisioncrafters.com) to share ideas and collaborate on agent development.

### Provide Feedback

Help shape the future of Agent File by opening GitHub issues with suggestions, feature requests, or compatibility challenges.

## 🎯 Conclusion

Agent File (.af) represents a paradigm shift in AI agent development, bringing standardization and portability to an ecosystem that desperately needed it. By providing a comprehensive format for serializing stateful agents, it enables unprecedented collaboration, version control, and deployment flexibility.

Whether you're a researcher sharing breakthrough agents, a developer building enterprise solutions, or an AI enthusiast exploring agent capabilities, Agent File provides the foundation for a more connected and collaborative AI ecosystem.

The format's growing adoption, with nearly 1,000 GitHub stars and active development, signals its importance in the future of AI agent development. As more frameworks adopt Agent File support, we're moving toward a world where sophisticated AI agents can be shared, modified, and deployed as easily as any other software component.

Start exploring Agent File today by downloading example agents, setting up Letta, and experiencing firsthand how this revolutionary format is transforming AI agent development.

* * *

_For more expert insights and tutorials on AI and automation, visit us at_[_decisioncrafters.com_](https://decisioncrafters.com/?ref=decisioncrafters.com)_._