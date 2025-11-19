# Solterra Content Agent - Next.js Example

A modern web application with AI-powered chat using:
- **Next.js 15** with App Router
- **TypeScript** for type safety
- **Tailwind CSS** for styling
- **Azure OpenAI** for the language model
- **Sitecore MCP** with OAuth 2.1 authentication

## Features

- ✅ OAuth 2.1 with PKCE for secure authentication
- ✅ MCP (Model Context Protocol) integration
- ✅ Server-side token management
- ✅ Real-time chat interface
- ✅ Responsive design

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
4. Callback handles token exchange
5. Tokens stored in httpOnly cookies
6. User redirected to chat interface

### Chat Flow

1. Messages sent to `/api/chat`
2. MCP token retrieved from secure cookies
3. Azure OpenAI processes the request
4. Response streamed back to UI

## Project Structure

```
nextjs_example/
├── app/
│   ├── api/
│   │   ├── auth/         # OAuth endpoints
│   │   └── chat/         # Chat API
│   ├── chat/            # Chat UI
│   └── page.tsx         # Landing page
├── lib/
│   └── mcp-oauth.ts     # OAuth utilities
└── mcp.json             # MCP configuration
```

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
