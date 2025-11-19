/**
 * API Route: Chat with Agent (Basic)
 * POST /api/chat
 */

import { NextRequest } from 'next/server';
import { cookies } from 'next/headers';
import { streamText, convertToCoreMessages, createUIMessageStreamResponse } from 'ai';
import { createAzure } from '@ai-sdk/azure';

export async function POST(request: NextRequest) {
  try {
    const { messages } = await request.json();

    // Get MCP token from cookies (for future use)
    const cookieStore = await cookies();
    const mcpToken = cookieStore.get('mcp_access_token')?.value;

    if (!mcpToken) {
      return new Response('Not authenticated. Please sign in.', { status: 401 });
    }

    const trim = (value?: string | null) => value?.trim() || undefined;

    const apiKey = trim(process.env.AZURE_OPENAI_API_KEY);
    const deploymentName = trim(process.env.AZURE_OPENAI_DEPLOYMENT);
    const apiVersion = trim(process.env.AZURE_OPENAI_API_VERSION) || '2024-08-01-preview';
    const endpoint = trim(process.env.AZURE_OPENAI_ENDPOINT)?.replace(/\/?$/, '');

    if (!apiKey || !deploymentName) {
      console.error('Missing Azure OpenAI configuration.');
      return new Response('Azure OpenAI is not configured.', { status: 500 });
    }

    const azure = createAzure({
      apiKey,
      apiVersion,
      useDeploymentBasedUrls: true,
      ...(endpoint ? { baseURL: `${endpoint}/openai` } : { resourceName: 'sc-marketplace-resource' }),
    });

    const model = azure(deploymentName);

    // Convert UI messages to core messages for the model
    const coreMessages = convertToCoreMessages(messages);

    console.log('Processing chat request with', coreMessages.length, 'messages');
    
    // Stream the response
    const result = streamText({
      model,
      messages: coreMessages,
      temperature: 0.7,
    });

    return createUIMessageStreamResponse({
      stream: result.toUIMessageStream(),
    });
  } catch (error) {
    console.error('Chat error:', error);
    return new Response('Failed to process chat request', { status: 500 });
  }
}
