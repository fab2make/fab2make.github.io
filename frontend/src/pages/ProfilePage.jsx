// src/pages/ProfilePage.jsx

import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import axios from 'axios';
import TagSelector from '../components/TagSelector';
import TemplateConfiguration from '../components/TemplateConfiguration';
import TemplateEditorModal from '../components/TemplateEditorModal';
import { ArrowPathIcon } from '@heroicons/react/24/outline';


// --- 常量定义 ---
import { API_BASE_URL } from '../config';
const ALL_INTERESTS = ["3D Printing", "Textile", "Laser cutting", "Wearable", "Electronics", "Sustainability", "Woodworking", "Robotic", "Assistive Technology"];
const ALL_MACHINES = ["3D Printer", "Laser Cutter", "Sewing Machine", "Vinyl Cutter", "CNC", "Inkjet Printer", "Knitting Machine"];
// const ALL_FOCUS_AREAS = ["Hardware", "Software", "Material", "Design", "HCI Research"];

// 为新用户或加载失败时提供一个安全的空白数据结构
const BLANK_PROFILE = {
    preferred_name: "",
    profile_image_url: "https://images.unsplash.com/photo-1640951613773-54706e06851d?q=80&w=1480&auto=format&fit=crop&ixlib=rb-4.1.0&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D",
    interests: [],
    // interest_description: "",
    machines: [],
    // selected_focus: [],
    blog_presets: [
        { id: 0, name: 'System Default', isDefault: true, template: [] }
    ],
};

function ProfilePage() {
    const { token, setUser } = useAuth();
    const [profile, setProfile] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [isEditingName, setIsEditingName] = useState(false);
    const [isSaving, setIsSaving] = useState(false);
    const [saveSuccess, setSaveSuccess] = useState(false);
    const nameInputRef = useRef(null);
    // --- ↓↓↓ 2. 新增用于控制弹窗的State ↓↓↓ ---
    const [isEditorOpen, setIsEditorOpen] = useState(false);
    const [editingPreset, setEditingPreset] = useState(null);
    // --- ↓↓↓ 新增：用于自动保存的核心部分 ↓↓↓ ---
    // 1. 创建一个ref来始终持有最新的profile state
    const profileRef = useRef(profile);
    // 2. 每次profile变化时，都更新这个ref
    useEffect(() => {
        profileRef.current = profile;
    });


    const fetchProfile = useCallback(async () => {
        if (token) {
            setLoading(true);
            try {
                const response = await axios.get(`${API_BASE_URL}/api/profile/`);
                const fetchedData = { ...BLANK_PROFILE, ...response.data };
                if (!fetchedData.blog_presets || fetchedData.blog_presets.length === 0) {
                    fetchedData.blog_presets = BLANK_PROFILE.blog_presets;
                }
                setProfile(fetchedData);
                setError('');
            } catch (err) {
                setError("Could not load your profile data.");
                setProfile(BLANK_PROFILE);
            } finally {
                setLoading(false);
            }
        } else {
            setLoading(false);
            setError("You must be logged in to view this page.");
        }
    }, [token]);
    useEffect(() => { fetchProfile(); }, [fetchProfile]);
    useEffect(() => { if (isEditingName && nameInputRef.current) { nameInputRef.current.focus(); nameInputRef.current.select(); } }, [isEditingName]);

    const handleTagToggle = (tag, type) => {
        if (!profile) return;
        const currentTags = profile[type] || [];
        const newTags = currentTags.includes(tag)
            ? currentTags.filter(t => t !== tag)
            : [...currentTags, tag];
        setProfile({ ...profile, [type]: newTags });
    };

    const handlePresetsChange = (newPresets) => {
        setProfile({ ...profile, blog_presets: newPresets });
    };

    // --- 3. 新增打开弹窗的处理器 ---
    const handleEditPreset = (preset) => {
        setEditingPreset(preset); // 记录下我们正在编辑哪个preset
        setIsEditorOpen(true);    // 打开弹窗
    };

    // --- 新增：关闭弹窗时的处理器 ---
    const handleCloseEditor = () => {
        setIsEditorOpen(false);
        // 在关闭时，可以触发一次即时保存，而不是等待用户离开页面
        handleSave();
    };

    const handleTemplateChange = (updatedTemplate) => {
        const newPresets = profile.blog_presets.map(p =>
            p.id === editingPreset.id ? { ...p, template: updatedTemplate } : p
        );
        handlePresetsChange(newPresets);
        // 更新正在编辑的preset state，以保证弹窗内数据同步
        setEditingPreset(prev => ({ ...prev, template: updatedTemplate }));
    };


    // 3. 将保存逻辑封装成一个可复用的函数
    const handleSave = useCallback(async () => {
        // 保存时，从ref中读取最新的profile数据，避免“陈旧状态”
        const currentProfile = profileRef.current;
        if (!token || !currentProfile) return;

        console.log("Auto-saving profile...", currentProfile);
        try {
            const payload = { ...currentProfile };
            delete payload.user;

            const response = await axios.patch(`${API_BASE_URL}/api/profile/`, payload);

            const updatedProfileData = { ...BLANK_PROFILE, ...response.data };
            setProfile(updatedProfileData);
            setUser(currentUser => ({ ...currentUser, profile: updatedProfileData }));
            console.log("Auto-save successful!");

        } catch (error) {
            console.error("Auto-save failed:", error.response?.data);
            setError("Auto-save failed. Your latest changes might not be persisted.");
        }
    }, [token, setUser]); // useCallback的依赖

    // 4. 设置一个在组件卸载时触发的effect
    useEffect(() => {
        // 这个effect只在组件首次加载时运行一次
        // 它返回的这个函数，就是我们的“清理函数”
        return () => {
            // 当用户离开这个页面（组件被卸载）时，执行一次保存操作
            handleSave();
        };
    }, [handleSave]); // 依赖于稳定版的handleSave函数

    const handleChange = (e) => {
        setProfile({ ...profile, [e.target.name]: e.target.value });
    };

    const handleButtonSave = async () => {
        if (!token || !profile) return;

        setIsSaving(true);
        setSaveSuccess(false);
        setError('');
        try {
            const payload = { ...profile };
            delete payload.user;

            const response = await axios.patch(`${API_BASE_URL}/api/profile/`, payload);

            const updatedProfileData = { ...BLANK_PROFILE, ...response.data };
            setProfile(updatedProfileData);
            setUser(currentUser => ({ ...currentUser, profile: updatedProfileData }));

            setSaveSuccess(true);
            // 3秒后让“成功”提示自动消失
            setTimeout(() => setSaveSuccess(false), 3000);
        } catch (error) {
            console.error("Failed to save profile:", error.response?.data);
            setError("Failed to save changes. Please check your input and try again.");
        } finally {
            setIsSaving(false);
        }
    };




    if (loading) return <div className="text-center p-10">Loading Profile...</div>;
    if (error && !profile) return <div className="text-center p-10 text-red-500">{error}</div>;
    // 如果profile存在，即使有save error，也继续渲染页面
    if (!profile) return null;




    return (
        <div className="min-h-screen bg-white grid grid-cols-12">
            <div className="col-span-2 hidden lg:block"></div>

            <div className="col-span-12 lg:col-span-8 px-6 md:px-12 py-12">
                <div className="flex justify-between items-center mb-12">
                    <h1 className="text-3xl font-bold text-gray-900">Account</h1>
                    <button onClick={handleButtonSave} disabled={isSaving} className="px-4 py-2 bg-gray-800 text-white text-sm font-semibold rounded-md hover:bg-gray-900 disabled:bg-gray-400 transition-colors">
                        {isSaving ? 'Saving...' : 'Save Changes'}
                    </button>
                </div>
                {saveSuccess && <div className="mb-4 p-3 bg-green-100 text-green-800 rounded-md text-sm">Profile saved successfully!</div>}
                {error && !saveSuccess && <div className="mb-4 p-3 bg-red-100 text-red-800 rounded-md text-sm">{error}</div>}


                {/* --- Personal Info 行 --- */}
                <div id="personal-info" className="md:grid md:grid-cols-10 md:gap-8 border-t border-slate-200 py-8">
                    <div className="md:col-span-3">
                        <h3 className="text-lg font-medium leading-6 text-gray-900">Personal Info</h3>
                        <p className="mt-1 text-sm text-gray-500">Your name and profile picture.</p>
                    </div>
                    <div className="mt-5 md:mt-0 md:col-span-7">
                        <div className="flex items-center gap-4">
                            <img className="h-12 w-12 rounded-full object-cover" src={profile.profile_image_url} alt="Profile" />
                            {isEditingName ? (
                                <input ref={nameInputRef} type="text" className="form-input text-lg font-medium w-full border-gray-300 rounded-md shadow-sm focus:border-gray-800 focus:ring-gray-800" value={profile.preferred_name} name="preferred_name" onChange={handleChange} onBlur={() => setIsEditingName(false)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === 'Escape') setIsEditingName(false); }} />
                            ) : (
                                <span className="text-lg font-medium text-gray-800 w-full p-2 cursor-pointer rounded-md hover:bg-slate-100" onDoubleClick={() => setIsEditingName(true)}>{profile.preferred_name}</span>
                            )}
                        </div>
                    </div>
                </div>

                {/* --- Interests & Expertise 行 --- */}
                <div id="interests-expertise" className="md:grid md:grid-cols-10 md:gap-8 border-t border-slate-200 py-8">
                    <div className="md:col-span-3">
                        <h3 className="text-lg font-medium leading-6 text-gray-900">Interests & Expertise</h3>
                        <p className="mt-1 text-sm text-gray-500">Let others know what you are passionate about.</p>
                    </div>
                    <div className="mt-5 md:mt-0 md:col-span-7 space-y-6">
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">Your general interests...</label>
                            <TagSelector availableTags={ALL_INTERESTS} selectedTags={profile.interests} onTagToggle={(tag) => handleTagToggle(tag, 'interests')} />
                        </div>
                        {/* <div>
                            <label className="block text-sm font-medium text-gray-700">Description of your interests</label>
                            <div className="mt-2">
                                <textarea name="interest_description" rows="3" className="form-textarea block w-full rounded-md border-gray-300 shadow-sm focus:border-gray-800 focus:ring-gray-800" value={profile.interest_description} onChange={handleChange}></textarea>
                            </div>
                        </div> */}
                    </div>
                </div>

                {/* --- Fabrication & Focus 行 --- */}
                <div id="fabrication-focus" className="md:grid md:grid-cols-10 md:gap-8 border-t border-slate-200 py-8">
                    <div className="md:col-span-3">
                        <h3 className="text-lg font-medium leading-6 text-gray-900">Fabrication & Focus</h3>
                        <p className="mt-1 text-sm text-gray-500">Your fabrication capabilities and primary direction.</p>
                    </div>
                    <div className="mt-5 md:mt-0 md:col-span-7 space-y-6">
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">Machines you want to access</label>
                            <TagSelector availableTags={ALL_MACHINES} selectedTags={profile.machines} onTagToggle={(tag) => handleTagToggle(tag, 'machines')} />
                        </div>
                        {/* <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">Primary focus areas</label>
                            <TagSelector availableTags={ALL_FOCUS_AREAS} selectedTags={profile.selected_focus} onTagToggle={(tag) => handleTagToggle(tag, 'selected_focus')} />
                        </div> */}
                    </div>
                </div>

                {/* --- Customize Blog Template 行 --- */}
                <div id="blog-template" className="md:grid md:grid-cols-10 md:gap-8 border-t border-b border-slate-200 py-8">
                    <div className="md:col-span-3">
                        <h3 className="text-lg font-medium leading-6 text-gray-900">Customize Blog Template</h3>
                        <p className="mt-1 text-sm text-gray-500">Manage your blog post presets.</p>
                    </div>
                    <div className="mt-5 md:mt-0 md:col-span-7">
                        <TemplateConfiguration
                            presets={profile.blog_presets}
                            onPresetsChange={handlePresetsChange}
                            onEditPreset={handleEditPreset}
                        // disabled={isSaving}
                        />
                    </div>
                </div>
            </div>

            {/* --- 5. 在页面底部渲染弹窗组件 --- */}
            <TemplateEditorModal
                isOpen={isEditorOpen}
                onClose={handleCloseEditor}
                preset={editingPreset}
                onTemplateChange={handleTemplateChange}
            />

            <div className="col-span-2 hidden lg:block"></div>
        </div>
    );
}

export default ProfilePage;