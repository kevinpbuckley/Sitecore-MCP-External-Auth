# Sitecore MCP Agent - Next.js Example

A modern web application with AI-powered chat using:
- **Next.js 16** with App Router
- **TypeScript** for type safety
- **Official MCP TypeScript SDK** (`@modelcontextprotocol/sdk`)
- **Tailwind CSS** for styling
- **Azure OpenAI** for the language model
- **Sitecore MCP** with OAuth 2.1 authentication

## Features

- ✅ **Official MCP SDK** - Uses `@modelcontextprotocol/sdk` for standard MCP protocol support
- ✅ **OAuth 2.1 with PKCE** - Secure authentication flow
- ✅ **MCP Tool Integration** - Automatic tool discovery and execution
- ✅ **Server-side token management** - Secure cookie-based auth
- ✅ **Real-time chat interface** - Stream responses from Azure OpenAI
- ✅ **Responsive design** - Works on desktop and mobile

## Architecture

This implementation uses the **official Model Context Protocol TypeScript SDK** which provides:
- Standard MCP client implementation
- SSE (Server-Sent Events) transport
- Tool discovery and execution
- Proper protocol compliance

Unlike custom implementations, this follows the official MCP specification and works with any MCP-compliant server.

## Setup

### 1. Install Dependencies

```bash
npm install
```

### 2. Configure Environment

Create `.env.local` from the sample:

```bash
cp .env.local.sample .env.local
```

Edit `.env.local` and add your credentials.

### 3. Run Development Server

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000)

## How It Works

### Authentication Flow

1. User clicks "Sign in with Sitecore"
2. OAuth flow initiates via `/api/auth/signin`
3. User authenticates and selects org/site in Sitecore
4. Callback handles token exchange at `/api/auth/callback`
5. Access token stored in httpOnly cookies
6. User redirected to chat interface

### Chat Flow with MCP Tools

1. **User sends message** → POST to `/api/chat`
2. **MCP Connection** → Creates MCP client using official SDK
   ```typescript
   const mcpClient = await createMCPClient({
     url: SITECORE_MCP_URL,
     accessToken: mcpToken
   });
   ```
3. **Tool Discovery** → Lists available tools from Sitecore MCP server
   ```typescript
   const mcpTools = await listMCPTools(mcpClient);
   ```
4. **OpenAI with Tools** → Sends message to Azure OpenAI with MCP tools
5. **Tool Execution** → When model requests a tool:
   - Calls MCP server via `callMCPTool()`
   - Returns result to model
   - Model synthesizes final response
6. **Stream Response** → Sends answer back to UI via SSE

### MCP Integration Details

The app uses the **official MCP TypeScript SDK** with these key components:

- **`lib/mcp-client.ts`**: MCP client utilities
  - `createMCPClient()` - Connects to Sitecore MCP server with SSE transport
  - `listMCPTools()` - Discovers available tools
  - `callMCPTool()` - Executes tool calls
  - `convertMCPToolsToOpenAI()` - Converts MCP tool schemas to OpenAI format

- **`app/api/chat/route.ts`**: Chat endpoint with tool calling
  - Initializes MCP client per request
  - Converts MCP tools to OpenAI function format
  - Handles tool call loop (request → tool execution → final response)
  - Properly closes MCP connection

## Project Structure

```
nextjs_example/
├── app/
│   ├── api/
│   │   ├── auth/           # OAuth endpoints
│   │   │   ├── signin/     # Initiate OAuth flow
│   │   │   └── callback/   # Handle OAuth callback
│   │   └── chat/           # Chat API with MCP tools
│   ├── chat/              # Chat UI component
│   └── page.tsx           # Landing page
├── lib/
│   ├── mcp-client.ts      # MCP SDK utilities (NEW)
│   └── mcp-oauth.ts       # OAuth utilities
└── mcp.json               # MCP server configuration
```

## Key Dependencies

- `@modelcontextprotocol/sdk` - Official MCP TypeScript SDK
- `openai` - OpenAI Node.js SDK (works with Azure OpenAI)
- `next` - Next.js framework
- `@ai-sdk/react` - React hooks for AI chat UI

## Security

- httpOnly cookies for token storage
- PKCE for OAuth security
- CSRF protection with state parameter
- Secure cookies in production

## Deployment

Deploy to Vercel, Azure, or any Node.js host.

Update environment variables for production:
- `NEXT_PUBLIC_APP_URL`
- `OAUTH_REDIRECT_URI`
- `NEXTAUTH_SECRET`

See `.env.local.sample` for all required variables.
