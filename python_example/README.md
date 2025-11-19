# Sitecore MCP Agent Framework Examples

This folder contains Python examples demonstrating how to use the Microsoft Agent Framework with Sitecore's Model Context Protocol (MCP) server.

## Prerequisites

- Python 3.13+
- Azure OpenAI resource with API access
- Sitecore MCP server access (OAuth 2.1 credentials)

## Installation

1. Install required packages:
```bash
pip install -r requirements.txt
```

2. Configure environment variables:
```bash
# Copy the sample environment file
cp .env.sample .env

# Edit .env with your actual values
```

Required environment variables in `.env`:
- `AZURE_OPENAI_ENDPOINT` - Your Azure OpenAI endpoint URL
- `AZURE_OPENAI_DEPLOYMENT` - Your deployment name (e.g., gpt-4.1-mini)
- `AZURE_OPENAI_API_KEY` - Your Azure OpenAI API key
- `AZURE_OPENAI_API_VERSION` - API version (default: 2025-01-01-preview)

3. Configure MCP server settings in `mcp.json`:
```json
{
  "servers": {
    "marketer": {
      "url": "https://edge-platform.sitecorecloud.io/mcp/marketer-mcp-prod",
      "oauth": {
        "authorizationUrl": "https://auth.sitecorecloud.io/oauth/authorize",
        "tokenUrl": "https://auth.sitecorecloud.io/oauth/token",
        "clientId": "your-client-id",
        "clientSecret": "your-client-secret",
        "scopes": ["openid", "profile"]
      }
    }
  }
}
```

## Scripts

### `simple_chat.py`
Basic chat example without MCP tools. Uses Azure OpenAI directly for simple conversations.

**Usage:**
```bash
python simple_chat.py
```

**Features:**
- Direct Azure OpenAI integration
- No MCP tools
- Simple chat loop

---

### `agent_with_mcp.py` ⭐ **Recommended**
Complete agent implementation using Sitecore MCP tools via the Agent Framework's built-in `MCPStreamableHTTPTool`.

**Usage:**
```bash
python agent_with_mcp.py
```

**Features:**
- OAuth 2.1 authentication with Sitecore MCP
- Automatic MCP tool discovery and integration
- Uses `MCPStreamableHTTPTool` for HTTP/SSE transport
- Access to Sitecore site management, content, and marketing tools

**Example queries:**
- "List all sites"
- "What languages does the solterra site support?"
- "Tell me about the solterra home page"

---

### `mcp_compliant_auth.py`
OAuth 2.1 authentication module for Sitecore MCP server. Used by other scripts.

**Features:**
- OAuth 2.1 with PKCE flow
- Token caching to `.mcp_token_cache.json`
- Automatic token refresh
- Browser-based authentication

**⚠️ Security Note:**
The bearer token is currently cached in `.mcp_token_cache.json` for development convenience. **This is NOT recommended for production environments.** For production:
- Use secure credential storage (Azure Key Vault, etc.)
- Implement proper token rotation
- Use managed identities where possible
- Never commit the token cache file to source control

---

### `agent_framework_mcp_auth.py`
**Note:** This approach requires Azure AI Foundry and `az login` authentication. It uses `AzureAIAgentClient` with `HostedMCPTool`, which is Azure AI Foundry-specific and does not support API key authentication.

**Use `agent_with_mcp.py` instead** if you want to use API key authentication.

---

### `simple_agent_with_mcp.py`
**Note:** This was an experimental manual MCP tool wrapper. The correct approach is to use `MCPStreamableHTTPTool` as demonstrated in `agent_with_mcp.py`.

## How It Works

### 1. MCP Authentication Flow

The `mcp_compliant_auth.py` module handles OAuth 2.1 authentication:

1. Loads MCP configuration from `mcp.json`
2. Checks for cached token in `.mcp_token_cache.json`
3. If no valid token exists:
   - Generates PKCE code challenge
   - Opens browser for user authentication
   - Starts local server to receive OAuth callback
   - Exchanges authorization code for access token
   - Caches token with expiration timestamp

### 2. MCP Tool Integration

The `agent_with_mcp.py` script uses Agent Framework's built-in MCP support:

1. Authenticates with Sitecore MCP server (gets bearer token)
2. Creates `MCPStreamableHTTPTool` with:
   - MCP server URL
   - Authorization header with bearer token
3. Creates `ChatAgent` with:
   - `AzureOpenAIChatClient` for LLM capabilities
   - `MCPStreamableHTTPTool` for Sitecore-specific tools
4. Agent automatically:
   - Discovers available MCP tools
   - Calls tools as needed to answer user queries
   - Synthesizes results into natural language responses

### 3. Available MCP Tools

The Sitecore MCP server provides tools for:
- **Site Management**: List sites, get site details, create/update sites
- **Content Management**: Retrieve pages, manage content items
- **Language Support**: Query supported languages per site
- **Marketing Operations**: Access marketing automation features

## Token Caching

**File:** `.mcp_token_cache.json`

**Format:**
```json
{
  "access_token": "Bearer eyJ...",
  "expires_at": "2025-11-20T10:44:06.064319",
  "token_type": "Bearer"
}
```

**Behavior:**
- Tokens are cached with a 5-minute buffer before expiration
- Cache file is automatically created on first authentication
- Excluded from git via `.gitignore`

**⚠️ Production Warning:**
This caching approach is for **development only**. In production:
- Store tokens in secure vaults (Azure Key Vault, HashiCorp Vault)
- Implement proper credential rotation policies
- Use short-lived tokens with refresh mechanisms
- Monitor and audit token usage
- Never store tokens in plain text files

## Troubleshooting

### "401 Unauthorized" Error
- Check your `AZURE_OPENAI_API_KEY` in `.env`
- Ensure your Azure OpenAI resource is accessible
- Verify the endpoint URL is correct (should end in `.openai.azure.com`)

### "MCP Authentication Failed"
- Check `mcp.json` OAuth configuration
- Verify client ID and client secret are correct
- Ensure redirect URI matches the callback server (default: `http://localhost:8888/callback`)
- Delete `.mcp_token_cache.json` to force re-authentication

### "No MCP Tools Available"
- Check that OAuth token is valid (delete cache and re-authenticate)
- Verify MCP server URL is accessible
- Ensure `Authorization` header is being sent with requests

### "Module not found" Errors
- Run `pip install -r requirements.txt`
- Ensure you're using Python 3.13+
- Check that all dependencies installed successfully

## Architecture

```
┌─────────────────────┐
│   User Input        │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│   ChatAgent         │
│  (Agent Framework)  │
└──────────┬──────────┘
           │
           ├──────────────────────┐
           ▼                      ▼
┌─────────────────────┐  ┌─────────────────────┐
│ AzureOpenAIChatClient│  │ MCPStreamableHTTPTool│
│  (LLM Reasoning)    │  │  (Sitecore Tools)   │
└─────────────────────┘  └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │  Sitecore MCP Server│
                         │  (OAuth Protected)  │
                         └─────────────────────┘
```

## Next Steps

1. **Explore MCP Tools**: Run `agent_with_mcp.py` and ask "what can you do?" to see available capabilities
2. **Review Documentation**: Check the [Agent Framework MCP guide](https://learn.microsoft.com/en-us/agent-framework/user-guide/model-context-protocol/using-mcp-tools)
3. **Secure Production Deployment**: Implement proper credential management before deploying to production
4. **Customize Agent Instructions**: Modify the agent's `instructions` parameter to specialize its behavior

## Additional Resources

- [Microsoft Agent Framework Documentation](https://learn.microsoft.com/en-us/agent-framework/)
- [Model Context Protocol Specification](https://modelcontextprotocol.io/)
- [Azure OpenAI Service Documentation](https://learn.microsoft.com/en-us/azure/ai-services/openai/)
- [Sitecore MCP Documentation](https://doc.sitecore.com/mp/en/developers/sdk/0/sitecore-marketplace-sdk/developer-guides.html)
