// src/context/AuthContext.jsx
import React, { createContext, useState, useContext, useEffect, useCallback } from 'react';
import axios from 'axios';
import { useNavigate } from 'react-router-dom';
import { API_BASE_URL } from '../config';



const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
    const [user, setUser] = useState(null);
    const [token, setToken] = useState(localStorage.getItem('authToken'));
    const [loading, setLoading] = useState(true);
    const navigate = useNavigate();
    const [assistantMessages, setAssistantMessages] = useState([]);
    const [isBrainstorming, setIsBrainstorming] = useState(false);
    const [brainstormResult, setBrainstormResult] = useState(null);


    useEffect(() => {
        const fetchUser = async () => {
            if (token) {
                axios.defaults.headers.common['Authorization'] = `Token ${token}`;
                try {
                    // dj-rest-auth提供了一个/user/接口来获取当前用户信息
                    const response = await axios.get(`${API_BASE_URL}/api/auth/user/`);
                    // 我们还需要获取Profile信息
                    const profileResponse = await axios.get(`${API_BASE_URL}/api/profile/`);
                    // 将User和Profile信息合并
                    setUser({ ...response.data, profile: profileResponse.data });
                } catch (error) {
                    console.error("Failed to fetch user with token, logging out.", error);
                    logout(); // Token无效，自动登出
                }
            }
            setLoading(false);
        };
        fetchUser();
    }, [token]);

    const login = async (email, password) => {
        try {
            const response = await axios.post(`${API_BASE_URL}/api/auth/login/`, { email, password });
            const { key } = response.data;
            localStorage.setItem('authToken', key);
            setToken(key); // 这会触发上面的useEffect来获取用户信息
            navigate('/profile'); // 登录成功后跳转到个人主页
            return { success: true };
        } catch (error) {
            console.error("Login failed", error.response?.data);
            return { success: false, errors: error.response?.data };
        }
    };

    // 接收 email, username, password, password2 四个参数
    const register = async (email, username, password, password2) => {
        try {
            await axios.post(`${API_BASE_URL}/api/auth/registration/`, {
                email,
                username,
                password1: password,
                password2: password2
            });
            await login(email, password);
            return { success: true, errors: {} }; // 成功时返回空错误对象
        } catch (error) {
            console.error("Registration failed", error.response?.data);
            // 失败时，返回完整的错误对象
            return { success: false, errors: error.response?.data };
        }
    };


    const logout = () => {
        // 不需要等待API返回，立即清除前端状态
        localStorage.removeItem('authToken');
        setToken(null);
        setUser(null);
        delete axios.defaults.headers.common['Authorization'];
        navigate('/'); // 登出后跳转到主页
        axios.post(`${API_BASE_URL}/api/auth/logout/`).catch(err => console.error("Logout API call failed", err));
    };

    const toggleSavePaper = async (paperId) => {
        if (!token) return; // 未登录则不执行

        // 乐观更新 (Optimistic Update): 先在前端修改UI
        const currentSavedPapers = user.profile.saved_papers || [];
        const isCurrentlySaved = currentSavedPapers.includes(paperId);
        const newSavedPapers = isCurrentlySaved
            ? currentSavedPapers.filter(id => id !== paperId)
            : [...currentSavedPapers, paperId];

        // 立即更新全局user state，让UI立刻响应
        setUser(prevUser => ({
            ...prevUser,
            profile: {
                ...prevUser.profile,
                saved_papers: newSavedPapers
            }
        }));

        // 然后再向后端发送API请求
        try {
            await axios.post(`${API_BASE_URL}/api/profile/toggle-save/`, { paper_id: paperId });
            // 如果成功，什么都不用做，因为UI已经更新了
        } catch (error) {
            console.error("Failed to toggle save status:", error);
            // 如果API请求失败，则回滚前端的UI更改
            setUser(prevUser => ({
                ...prevUser,
                profile: {
                    ...prevUser.profile,
                    saved_papers: currentSavedPapers // 恢复到操作前的状态
                }
            }));
        }
    };

    const fetchBrainstormSuggestion = useCallback(async (query) => {
        if (!token || !query) return;

        setIsBrainstorming(true);
        setBrainstormResult(null); // Clear previous results

        try {
            const response = await axios.post(`${API_BASE_URL}/api/chat/brainstorm/`, { query });
            setBrainstormResult(response.data.suggestion);
        } catch (error) {
            console.error("Brainstorm request failed:", error);
            setBrainstormResult(error.response?.status === 429 && error.response.data?.error
                ? error.response.data.error
                : "Sorry, we couldn't generate suggestions right now. Please try again later.");
        } finally {
            setIsBrainstorming(false);
        }
    }, [token]); // 依赖项是 token，因为函数内部用到了它

    const clearBrainstormResult = useCallback(() => {
        setBrainstormResult(null);
        setIsBrainstorming(false);
    }, []); // 这个函数没有依赖项，所以是空数组


    const value = {
        user, token, loading, login, logout, register, setUser, toggleSavePaper, assistantMessages, setAssistantMessages, isBrainstorming,
        brainstormResult,
        fetchBrainstormSuggestion,
        clearBrainstormResult
    };

    return (
        <AuthContext.Provider value={value}>
            {!loading && children}
        </AuthContext.Provider>
    );
};

export const useAuth = () => {
    return useContext(AuthContext);
};