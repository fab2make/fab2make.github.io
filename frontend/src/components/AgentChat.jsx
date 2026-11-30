import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import axios from 'axios';
import { API_BASE_URL } from '../config';
import { PaperAirplaneIcon } from '@heroicons/react/24/solid';
import clsx from 'clsx';
import { useAuth } from '../context/AuthContext'; // 1. 导入 useAuth Hook
import { Link } from 'react-router-dom'; // 导入 Link 以创建登录链接


// 一个小型的用户头像组件
const UserAvatar = () => (
    <div className="w-8 h-8 rounded-full bg-gray-200 flex items-center justify-center flex-shrink-0">
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" className="w-5 h-5 text-gray-500">
            <path fillRule="evenodd" d="M7.5 6a4.5 4.5 0 119 0 4.5 4.5 0 01-9 0zM3.751 20.105a8.25 8.25 0 0116.498 0 .75.75 0 01-.437.695A18.683 18.683 0 0112 22.5c-2.786 0-5.433-.608-7.812-1.7a.75.75 0 01-.437-.695z" clipRule="evenodd" />
        </svg>
    </div>
);

// 一个小型的AI头像组件
const AssistantAvatar = () => (
    <div className="w-8 h-8 rounded-full bg-gray-800 text-white flex items-center justify-center flex-shrink-0">
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" className="w-5 h-5">
            <path d="M12.378 1.602a.75.75 0 00-.756 0L3 7.232l9 4.923 9-4.923-8.622-5.63zM21 8.732l-9 4.923-9-4.923v6.038l9 4.923 9-4.923V8.732z" />
        </svg>
    </div>
);


const AgentChat = ({ paperId, messages, setMessages }) => {
    const { user } = useAuth(); // 2. 从全局Context获取当前用户信息
    // const [messages, setMessages] = useState([]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const chatEndRef = useRef(null);

    useEffect(() => {
        chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);

    const handleSendMessage = async (e) => {
        e.preventDefault();
        if (!input.trim() || isLoading) return;

        // 1. 把用户新消息加到列表里
        const userMessage = { role: 'user', content: input };
        const newMessages = [...messages, userMessage];
        setMessages(newMessages);
        setInput('');
        setIsLoading(true);

        try {
            // 2. 发起 fetch POST 请求
            const resp = await fetch(`${API_BASE_URL}/api/chat/chat/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Token ${localStorage.getItem('authToken')}`
                },
                body: JSON.stringify({
                    paper_id: paperId,
                    messages: newMessages
                })
            });
            if (!resp.ok) {
                const body = await resp.json().catch(() => ({}));
                throw new Error(resp.status === 429 && body.error ? body.error : `HTTP ${resp.status}`);
            }

            // 3. 先在消息里插入一个空的 assistant 占位
            setMessages(prev => [
                ...prev,
                { role: 'assistant', content: '' }
            ]);

            // 4. 拿到可读流 reader
            const reader = resp.body.getReader();
            const decoder = new TextDecoder('utf-8');
            let done = false;
            let firstChunk = true;

            // 5. 循环读取每个 chunk
            while (!done) {
                const { value, done: readerDone } = await reader.read();
                done = readerDone;
                if (value) {
                    // 解码成字符串
                    let chunk = decoder.decode(value, { stream: true });
                    // 如果你后端用的是 SSE (text/event-stream) 并且每行前缀了 "data: "，就把它去掉：
                    chunk = chunk.replace(/^data:\s*/, '');
                    if (firstChunk) {
                        setIsLoading(false);
                        firstChunk = false;
                    }

                    // 6. 更新最后一条 assistant 消息的 content
                    setMessages(prev => {
                        const copy = [...prev];
                        const last = copy[copy.length - 1];
                        copy[copy.length - 1] = {
                            ...last,
                            content: last.content + chunk
                        };
                        return copy;
                    });
                }
            }
        } catch (err) {
            console.error('Chat API error:', err);
            setMessages(prev => [
                ...prev,
                { role: 'assistant', content: err.message.startsWith('HTTP') ? 'chat API error.' : err.message }
            ]);
        } finally {
            setIsLoading(false);
        }
    };


    const renderInputArea = () => {
        // 如果用户已登录 (user 对象存在)
        if (user) {
            return (
                <form onSubmit={handleSendMessage} className="relative">
                    <input
                        type="text"
                        className="form-input w-full p-3 pr-12 rounded-full border-gray-300 focus:ring-gray-800 focus:border-gray-800 transition-colors"
                        placeholder="Ask a question about this paper..."
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        disabled={isLoading}
                        autoComplete="off"
                    />
                    <button type="submit" disabled={isLoading || !input.trim()} className="absolute inset-y-0 right-0 flex items-center pr-4 text-gray-400 hover:text-gray-800 disabled:text-gray-300 disabled:cursor-not-allowed transition-colors">
                        <PaperAirplaneIcon className="h-5 w-5" />
                    </button>
                </form>
            );
        }

        // 如果用户未登录
        return (
            <div className="text-center p-4 bg-gray-50 rounded-lg">
                <p className="text-sm text-gray-600">
                    <Link to="/login" className="font-semibold text-gray-800 hover:underline">Log in</Link> to use this feature.
                </p>
            </div>
        );
    };

    return (
        <div className="flex flex-col h-full bg-white">
            <div className="flex-grow p-4 space-y-6 overflow-y-auto">
                {messages.map((msg, index) => (
                    <div key={index} className={clsx('flex items-start gap-3', msg.role === 'user' ? 'justify-end' : 'justify-start')}>
                        {msg.role === 'assistant' && <AssistantAvatar />}
                        <div className={clsx(
                            'px-4 py-2 rounded-lg max-w-2xl prose prose-sm', // 使用prose来美化Markdown
                            msg.role === 'user' ? 'bg-gray-800 text-white rounded-br-none' : 'bg-slate-100 text-gray-800 rounded-bl-none'
                        )}>
                            {/* --- ↓↓↓ 2. 使用ReactMarkdown来渲染内容 ↓↓↓ --- */}
                            <ReactMarkdown>{msg.content}</ReactMarkdown>
                        </div>
                        {msg.role === 'user' && <UserAvatar />}
                    </div>
                ))}
                {isLoading && (
                    <div className="flex items-start gap-3 justify-start">
                        <AssistantAvatar />
                        <div className="px-4 py-2 rounded-lg bg-slate-100">
                            {/* --- ↓↓↓ 这是唯一的修改点 ↓↓↓ --- */}
                            <div className="flex items-center justify-center space-x-1 h-5">
                                <span className="inline-block w-2 h-2 bg-gray-400 rounded-full animate-pulse"></span>
                                <span className="inline-block w-2 h-2 bg-gray-400 rounded-full animate-pulse delay-300"></span>
                                <span className="inline-block w-2 h-2 bg-gray-400 rounded-full animate-pulse delay-600"></span>
                            </div>
                            {/* --- ↑↑↑ 修改结束 ↑↑↑ --- */}
                        </div>
                    </div>
                )}
                <div ref={chatEndRef} />
            </div>
            <div className="p-4 border-t border-gray-100 bg-white">
                {renderInputArea()}
            </div>
        </div>
    );
};


export default AgentChat;