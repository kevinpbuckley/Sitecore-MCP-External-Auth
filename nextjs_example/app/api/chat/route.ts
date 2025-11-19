/**
 * API Route: Chat with MCP Tools
 * POST /api/chat
 * Uses official @modelcontextprotocol/sdk for MCP integration
 */

import { NextRequest } from 'next/server';
import { cookies } from 'next/headers';
import { OpenAI } from 'openai';
import {
  createMCPClient,
  listMCPTools,
  callMCPTool,
  convertMCPToolsToOpenAI,
  closeMCPClient,
} from '@/lib/mcp-client';

export async function POST(request: NextRequest) {
  let mcpClient: Awaited<ReturnType<typeof createMCPClient>> | null = null;

  try {
    const { messages } = await request.json();

    // Get MCP token from cookies
    const cookieStore = await cookies();
    const mcpToken = cookieStore.get('mcp_access_token')?.value;

    if (!mcpToken) {
      return new Response('Not authenticated. Please sign in.', { status: 401 });
    }

    const trim = (value?: string | null) => value?.trim() || undefined;

    const apiKey = trim(process.env.AZURE_OPENAI_API_KEY);
    const deploymentName = trim(process.env.AZURE_OPENAI_DEPLOYMENT);
    const apiVersion = trim(process.env.AZURE_OPENAI_API_VERSION) || '2025-01-01-preview';
    const endpoint = trim(process.env.AZURE_OPENAI_ENDPOINT);
    const mcpUrl = trim(process.env.SITECORE_MCP_URL) || 'https://edge-platform.sitecorecloud.io/mcp/marketer-mcp-prod';

    if (!apiKey || !deploymentName || !endpoint) {
      console.error('Missing Azure OpenAI configuration.');
      return new Response('Azure OpenAI is not configured.', { status: 500 });
    }

    // Initialize OpenAI client for Azure
    const openai = new OpenAI({
      apiKey,
      baseURL: `${endpoint}/openai/deployments/${deploymentName}`,
      defaultQuery: { 'api-version': apiVersion },
      defaultHeaders: { 'api-key': apiKey },
    });

    // Connect to MCP server and get tools
    console.log('Connecting to MCP server:', mcpUrl);
    mcpClient = await createMCPClient({
      url: mcpUrl,
      accessToken: mcpToken,
    });

    const mcpTools = await listMCPTools(mcpClient);
    console.log(`Discovered ${mcpTools.length} MCP tools`);

    // Convert MCP tools to OpenAI function format
    const tools = convertMCPToolsToOpenAI(mcpTools);

    // Create streaming response
    const encoder = new TextEncoder();
    const stream = new ReadableStream({
      async start(controller) {
        try {
          // Initial completion with tools
          const currentMessages: OpenAI.Chat.ChatCompletionMessageParam[] = [...messages];
          let continueLoop = true;

          while (continueLoop) {
            const completion = await openai.chat.completions.create({
              model: deploymentName,
              messages: currentMessages,
              tools: tools.length > 0 ? tools : undefined,
              tool_choice: tools.length > 0 ? 'auto' : undefined,
              stream: false,
              temperature: 0.7,
            });

            const choice = completion.choices[0];
            
            if (!choice) {
              break;
            }

            // Check if model wants to call tools
            if (choice.finish_reason === 'tool_calls' && choice.message.tool_calls) {
              console.log(`Model requested ${choice.message.tool_calls.length} tool call(s)`);
              
              // Add assistant message with tool calls
              currentMessages.push(choice.message);

              // Execute each tool call
              for (const toolCall of choice.message.tool_calls) {
                if (toolCall.type !== 'function') continue;
                
                const toolName = toolCall.function.name;
                const toolArgs = JSON.parse(toolCall.function.arguments);

                console.log(`Calling tool: ${toolName} with args:`, toolArgs);

                try {
                  const toolResult = await callMCPTool(mcpClient!, toolName, toolArgs);
                  
                  // Add tool response to messages
                  currentMessages.push({
                    role: 'tool',
                    tool_call_id: toolCall.id,
                    content: toolResult,
                  });

                  console.log(`Tool ${toolName} result:`, toolResult.substring(0, 100));
                } catch (error) {
                  console.error(`Error calling tool ${toolName}:`, error);
                  currentMessages.push({
                    role: 'tool',
                    tool_call_id: toolCall.id,
                    content: `Error: ${error instanceof Error ? error.message : 'Tool execution failed'}`,
                  });
                }
              }
            } else {
              // No more tool calls, stream the final response
              const content = choice.message.content || '';
              controller.enqueue(encoder.encode(`data: ${JSON.stringify({ content })}\n\n`));
              continueLoop = false;
            }
          }

          controller.enqueue(encoder.encode('data: [DONE]\n\n'));
          controller.close();
        } catch (error) {
          console.error('Stream error:', error);
          controller.error(error);
        } finally {
          // Clean up MCP connection
          if (mcpClient) {
            await closeMCPClient(mcpClient);
          }
        }
      },
    });

    return new Response(stream, {
      headers: {
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive',
      },
    });
  } catch (error) {
    console.error('Chat error:', error);
    
    // Clean up MCP connection on error
    if (mcpClient) {
      await closeMCPClient(mcpClient);
    }
    
    return new Response(
      JSON.stringify({ error: 'Failed to process chat request' }),
      { status: 500, headers: { 'Content-Type': 'application/json' } }
    );
  }
}
