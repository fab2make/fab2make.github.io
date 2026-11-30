import React, { useState, useEffect, useRef } from 'react';
import { useAuth } from '../context/AuthContext';
import axios from 'axios';
import { API_BASE_URL } from '../config';
import { PaperAirplaneIcon } from '@heroicons/react/24/solid';
import { Link } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import clsx from 'clsx';

// --- 子组件：用户头像 ---
const UserAvatar = () => (
    <div className="flex-shrink-0 w-8 h-8 bg-gray-200 rounded-full flex items-center justify-center">
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" className="w-5 h-5 text-gray-500">
            <path fillRule="evenodd" d="M7.5 6a4.5 4.5 0 119 0 4.5 4.5 0 01-9 0zM3.751 20.105a8.25 8.25 0 0116.498 0 .75.75 0 01-.437.695A18.683 18.683 0 0112 22.5c-2.786 0-5.433-.608-7.812-1.7a.75.75 0 01-.437-.695z" clipRule="evenodd" />
        </svg>
    </div>
);

// --- 子组件：AI助理头像 ---
const AssistantAvatar = () => (
    <div className="flex-shrink-0 w-8 h-8 text-white bg-gray-800 rounded-full flex items-center justify-center">
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" className="w-5 h-5">
            <path d="M12.378 1.602a.75.75 0 00-.756 0L3 7.232l9 4.923 9-4.923-8.622-5.63zM21 8.732l-9 4.923-9-4.923v6.038l9 4.923 9-4.923V8.732z" />
        </svg>
    </div>
);

// --- 子组件：渲染带超链接的Markdown文本 (已修复) ---
const RenderWithLinks = ({ text, titleIdMap }) => {

    // 自定义渲染器，用于处理 **加粗** 的文本
    const CustomStrong = ({ children }) => {
        // --- 关键修改在这里 ---
        // 使用 String(children).trim() 来确保完整获取标题文本，
        // 而不是之前的 children[0]，这样更健壮。
        const title = String(children).trim();
        const paperId = titleIdMap[title];

        // 如果在map中找到了ID，渲染为<Link>
        if (paperId) {
            return (
                <Link to={`/papers/${paperId}`} className="font-bold text-gray-900 hover:underline">
                    {title}
                </Link>
            );
        }

        // 否则，渲染为普通的<strong>标签
        return <strong className="font-semibold">{title}</strong>;
    };

    return (
        // 使用 prose 来提供基础样式。
        // prose-p:my-4 类给每个段落(p标签)增加上下外边距，实现段间距。
        <div className="prose prose-sm max-w-none prose-p:my-8 whitespace-pre-wrap">
            <ReactMarkdown
                components={{
                    // 告诉ReactMarkdown使用我们的自定义组件来渲染'strong' (**) 元素
                    strong: CustomStrong,
                }}
            >
                {text}
            </ReactMarkdown>
        </div>
    );
};


const AssistantPage = () => {
  const { assistantMessages, setAssistantMessages } = useAuth();
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const chatEndRef = useRef(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [assistantMessages]);

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMessage = { role: 'user', content: input };
    const currentMessagesForApi = [...assistantMessages, userMessage].map(msg => ({
        role: msg.role,
        content: msg.content // 直接取 content 即可，因为所有消息的 content 都是 string
    }));
    
    setAssistantMessages(prev => [...prev, userMessage]);
    setInput('');
    setIsLoading(true);

    try {
      const assistantResponse = await axios.post(`${API_BASE_URL}/api/chat/assistant/`, {
        messages: currentMessagesForApi,
      }, {
        headers: { 'Authorization': `Token ${localStorage.getItem('authToken')}` }
      });
      
      const rawText = assistantResponse.data.response_text;
      const titles = rawText.match(/\*\*(.*?)\*\*/g)?.map(t => t.slice(2, -2)) || [];
      let titleIdMap = {};

      if (titles.length > 0) {
        try {
            const titleResponse = await axios.post(`${API_BASE_URL}/api/papers/find-by-titles/`, { titles });
            titleIdMap = titleResponse.data;
        } catch (titleError) {
            console.error("Failed to fetch paper IDs for titles:", titleError);
        }
      }
      
      const finalAssistantMessage = {
          role: 'assistant',
          content: rawText,
          titleIdMap: titleIdMap
      };

      setAssistantMessages(prev => [...prev, finalAssistantMessage]);

    } catch (error) {
      console.error("Assistant API error:", error);
      const errorMessage = { role: 'assistant', content: (error.response?.status === 429 && error.response.data?.error) || "Sorry, I encountered an error. Please try again.", isError: true };
      setAssistantMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full bg-white max-w-4xl mx-auto">
      <div className="flex-grow p-4 space-y-6 overflow-y-auto">
        {assistantMessages.length === 0 && (
            <div className="text-center p-8 text-gray-500">
                <h2 className="text-2xl font-semibold text-gray-800">Research Assistant</h2>
                <p className="mt-2">Ask me anything about HCI personal fabrication!</p>
            </div>
        )}

        {assistantMessages.map((msg, index) => (
          <div key={index} className={clsx('flex items-start gap-3', msg.role === 'user' ? 'justify-end' : 'justify-start')}>
            {msg.role === 'assistant' && <AssistantAvatar />}
            <div className={clsx(
                'px-4 py-3 rounded-lg max-w-2xl break-words', 
                msg.role === 'user' ? 'bg-gray-800 text-white rounded-br-none' : 'bg-slate-100 text-gray-800 rounded-bl-none'
            )}>
              {msg.role === 'assistant' && msg.titleIdMap ? (
                <RenderWithLinks text={msg.content} titleIdMap={msg.titleIdMap} />
              ) : msg.isError ? (
                <p className="text-red-500">{msg.content}</p>
              ) : (
                msg.content
              )}
            </div>
            {msg.role === 'user' && <UserAvatar />}
          </div>
        ))}
        
        {isLoading && (
            <div className="flex items-start gap-3 justify-start">
                <AssistantAvatar />
                <div className="px-4 py-2 rounded-lg bg-slate-100">
                    <div className="flex items-center justify-center space-x-1 h-5">
                        <span className="inline-block w-2 h-2 bg-gray-400 rounded-full animate-pulse"></span>
                        <span className="inline-block w-2 h-2 bg-gray-400 rounded-full animate-pulse delay-100"></span>
                        <span className="inline-block w-2 h-2 bg-gray-400 rounded-full animate-pulse delay-200"></span>
                    </div>
                </div>
            </div>
        )}
        <div ref={chatEndRef} />
      </div>
      
      <div className="p-4 border-t bg-white">
        <form onSubmit={handleSendMessage} className="relative">
          <input
            type="text"
            className="form-input w-full p-3 pr-12 rounded-full border-gray-300 focus:ring-gray-800 focus:border-gray-800 transition-colors"
            placeholder="e.g., I want to build flexible 3D prints..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={isLoading}
            autoComplete="off"
          />
          <button type="submit" disabled={isLoading || !input.trim()} className="absolute inset-y-0 right-0 flex items-center pr-4 text-gray-400 hover:text-gray-800 disabled:text-gray-300 disabled:cursor-not-allowed transition-colors">
            <PaperAirplaneIcon className="h-5 w-5" />
          </button>
        </form>
      </div>
    </div>
  );
};

export default AssistantPage;