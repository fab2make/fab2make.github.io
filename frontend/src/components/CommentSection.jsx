// src/components/CommentSection.jsx
// src/components/CommentSection.jsx

import React, { useState, useRef } from 'react';
import { PaperClipIcon, PaperAirplaneIcon, XCircleIcon } from '@heroicons/react/24/solid';

// 1. 组件现在接收 comments 和 setComments 作为 props
const CommentSection = ({ comments, setComments }) => {
  // 2. 我们移除了组件内部的 const [comments, setComments] = useState([]);
  
  const [newComment, setNewComment] = useState('');
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState('');
  const fileInputRef = useRef(null);

  const handleImageSelect = (e) => {
    const file = e.target.files[0];
    if (file) {
      setImageFile(file);
      setImagePreview(URL.createObjectURL(file));
    }
  };

  const handleRemoveImage = () => {
    setImageFile(null);
    setImagePreview('');
    if(fileInputRef.current) {
        fileInputRef.current.value = "";
    }
  };

  const handleCommentSubmit = (e) => {
    e.preventDefault();
    if (!newComment.trim() && !imageFile) return;

    const newCommentObject = {
      author: 'Annon Maker',
      avatar: 'data:image/svg+xml;charset=UTF-8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="%239CA3AF"><path fill-rule="evenodd" d="M18.685 19.097A9.723 9.723 0 0021.75 12c0-5.385-4.365-9.75-9.75-9.75S2.25 6.615 2.25 12a9.723 9.723 0 003.065 7.097A9.716 9.716 0 0012 21.75a9.716 9.716 0 006.685-2.653zm-12.54-1.285A7.486 7.486 0 0112 15a7.486 7.486 0 015.855 2.812A8.224 8.224 0 0112 20.25a8.224 8.224 0 01-5.855-2.438zM15.75 9a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0z" clip-rule="evenodd" /></svg>',
      text: newComment,
      image: imagePreview,
      timestamp: new Date(),
    };
    
    // 3. 这里现在调用的是从 props 传来的 setComments 函数
    setComments([newCommentObject, ...comments]);
    
    setNewComment('');
    handleRemoveImage();
  };

    return (
        <div className="p-4">
            <form onSubmit={handleCommentSubmit} className="relative">
                <textarea
                    rows="3"
                    className="form-textarea block w-full rounded-md border-gray-100 border shadow-sm focus:border-gray-800 focus:ring-gray-800 sm:text-sm p-3 pr-20"
                    placeholder="Add your comment or upload an image..."
                    value={newComment}
                    onChange={(e) => setNewComment(e.target.value)}
                />
                <div className="absolute top-0 right-0 p-2 flex flex-col gap-y-2">
                    <button
                        type="submit"
                        className="p-2 rounded-full text-white bg-gray-800 hover:bg-gray-900 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-700"
                        aria-label="Send comment"
                    >
                        <PaperAirplaneIcon className="h-4 w-4" />
                    </button>
                    {/* 这个按钮会触发隐藏的文件输入框 */}
                    <button
                        type="button"
                        onClick={() => fileInputRef.current.click()}
                        className="p-2 rounded-full text-gray-500 bg-gray-100 hover:bg-gray-200 focus:outline-none"
                        aria-label="Attach file"
                    >
                        <PaperClipIcon className="h-4 w-4" />
                    </button>
                </div>

                {/* 隐藏的文件输入框 */}
                <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleImageSelect}
                    className="hidden"
                    accept="image/png, image/jpeg, image/gif" // 只接受图片文件
                />
            </form>

            {/* 图片预览区域 */}
            {imagePreview && (
                <div className="mt-4 relative w-32 h-32">
                    <img src={imagePreview} alt="Preview" className="w-full h-full object-cover rounded-md" />
                    <button
                        onClick={handleRemoveImage}
                        className="absolute -top-2 -right-2 bg-white rounded-full text-gray-500 hover:text-gray-800"
                        aria-label="Remove image"
                    >
                        <XCircleIcon className="h-6 w-6" />
                    </button>
                </div>
            )}

            {/* 已有评论的展示区域 */}
            <div className="mt-6 space-y-6">
                {comments.map((comment, index) => (
                    <div key={index} className="flex items-start space-x-3">
                        <img
                            className="h-8 w-8 rounded-full"
                            src={comment.avatar}
                            alt={`${comment.author}'s avatar`}
                        />
                        <div className="flex-1 bg-slate-50 p-3 rounded-lg">
                            <div className="text-xs flex items-center">
                                <p className="font-semibold text-gray-900">{comment.author}</p>
                                <p className="text-gray-500 ml-2">
                                    {comment.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                                </p>
                            </div>
                            {/* 如果评论有文本，则显示 */}
                            {comment.text && <p className="text-sm text-gray-800 mt-2 whitespace-pre-wrap">{comment.text}</p>}
                            {/* 如果评论有图片，则显示 */}
                            {comment.image && (
                                <div className="mt-2">
                                    <img src={comment.image} alt="Comment attachment" className="max-w-xs max-h-48 rounded-md" />
                                </div>
                            )}
                        </div>
                    </div>
                ))}
            </div>
        </div>
    );
};

export default CommentSection;