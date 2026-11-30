// src/pages/CollectionsPage.jsx

import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import axios from 'axios';
import { API_BASE_URL } from '../config';
import PaperCard from '../components/PaperCard';
import { BookmarkIcon } from '@heroicons/react/24/outline';

const CollectionsPage = () => {
    const { user } = useAuth(); // 从全局Context获取用户信息
    const [savedPapers, setSavedPapers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        const fetchSavedPapers = async () => {
            // 1. 从user对象中安全地获取收藏的论文ID列表
            const savedIds = user?.profile?.saved_papers;

            // 2. 只有当存在收藏ID时，才去请求API
            if (savedIds && savedIds.length > 0) {
                try {
                    setLoading(true);
                    setError('');
                    
                    // 3. 向 /api/papers/ 发送一个带ID列表的GET请求
                    const response = await axios.get(`${API_BASE_URL}/api/papers/`, {
                        params: { 
                            ids: savedIds.join(',') // 将ID数组转换为逗号分隔的字符串, e.g., "2,4,55"
                        }
                    });
                    
                    // 假设后端对这个特定请求不分页，直接返回列表
                    // 如果后端依然分页，则使用 response.data.results
                    setSavedPapers(response.data.results || response.data); 
                } catch (err) {
                    console.error("Failed to fetch saved papers:", err);
                    setError("Could not load your saved papers. Please try again later.");
                } finally {
                    setLoading(false);
                }
            } else {
                // 如果没有收藏的ID，直接设置为空，停止加载
                setSavedPapers([]);
                setLoading(false);
            }
        };

        // 只有在user对象加载完毕后才执行
        if (user) {
            fetchSavedPapers();
        } else {
            // 如果user对象还未加载，暂时保持loading状态
            setLoading(true);
        }
    }, [user]); // 当user对象（特别是收藏列表）变化时，重新获取数据

    const renderContent = () => {
        if (loading) {
            return <p className="text-gray-500">Loading your collections...</p>;
        }
    
        if (error) {
            return <p className="text-red-500">{error}</p>;
        }
    
        if (savedPapers.length === 0) {
            return (
                <div className="text-center text-gray-500">
                    <BookmarkIcon className="mx-auto h-12 w-12 text-gray-400" />
                    <h3 className="mt-2 text-sm font-semibold text-gray-900">No saved papers</h3>
                    <p className="mt-1 text-sm text-gray-500">You haven’t saved any papers yet. Start exploring and save papers to see them here.</p>
                </div>
            );
        }

        return (
            <div className="space-y-8">
                {savedPapers.map((paper) => (
                    <PaperCard 
                        key={paper.id} 
                        paper={paper} 
                    />
                ))}
            </div>
        );
    };

    return (
        <div className="min-h-screen grid grid-cols-12 bg-slate-50">
            <div className="col-span-1 hidden md:block"></div>
            <div className="col-span-12 md:col-span-10">
                <header className="px-6 md:px-8 py-4 border-b border-slate-200">
                    <h1 className="text-2xl font-bold text-gray-900">My Collections</h1>
                </header>
                <div className="p-6 md:p-8">
                    {renderContent()}
                </div>
            </div>
            <div className="col-span-1 hidden md:block"></div>
        </div>
    );
};

export default CollectionsPage;