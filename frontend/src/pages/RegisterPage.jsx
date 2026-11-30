// src/pages/RegisterPage.jsx

import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { Link } from 'react-router-dom';
import clsx from 'clsx';

const RegisterPage = () => {
  // 为注册表单创建state
  const [email, setEmail] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [password2, setPassword2] = useState('');
  
  // 这个state将用来存储从后端返回的、结构化的错误信息
  const [errors, setErrors] = useState({});
  const [isSubmitting, setIsSubmitting] = useState(false);

  const { register } = useAuth();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrors({}); // 每次提交前，先清空旧的错误
    setIsSubmitting(true);

    // 前端先做一个简单的密码匹配检查
    if (password !== password2) {
      setErrors({ password2: ["Passwords do not match."] });
      setIsSubmitting(false);
      return;
    }

    const result = await register(email, username, password, password2);

    if (!result.success) {
      // 如果注册失败，将后端返回的完整错误对象设置到state中
      setErrors(result.errors || { non_field_errors: ['An unknown error occurred.'] });
    }
    // 成功后，register函数内部会自动处理登录和跳转
    setIsSubmitting(false);
  };

  return (
    <div className="flex items-center justify-center min-h-screen bg-slate-100">
      <div className="p-8 bg-white rounded-lg shadow-md w-full max-w-md">
        <h2 className="text-2xl font-bold text-center mb-6">Create your HCI Fab Collection Account</h2>
        <form onSubmit={handleSubmit} noValidate>
          {/* 显示那些不属于任何特定字段的通用错误 */}
          {errors.non_field_errors && <p className="text-red-500 text-sm mb-4 text-center">{errors.non_field_errors[0]}</p>}

          <div className="mb-4">
            <label htmlFor="email" className="block text-sm font-medium text-gray-700">Email Address</label>
            <input 
              id="email"
              type="email" 
              value={email} 
              onChange={e => setEmail(e.target.value)} 
              required 
              // 当这个字段有错误时，边框变红
              className={clsx("form-input mt-1 block w-full rounded-md shadow-sm", errors.email ? "border-red-500" : "border-gray-300")}
            />
            {/* 如果errors state中有email这个键，就显示对应的第一条错误信息 */}
            {errors.email && <p className="text-red-500 text-xs mt-1">{errors.email[0]}</p>}
          </div>
          
          <div className="mb-4">
            <label htmlFor="username" className="block text-sm font-medium text-gray-700">Username</label>
            <input 
              id="username"
              type="text" 
              value={username} 
              onChange={e => setUsername(e.target.value)} 
              required 
              className={clsx("form-input mt-1 block w-full rounded-md shadow-sm", errors.username ? "border-red-500" : "border-gray-300")}
            />
            {errors.username && <p className="text-red-500 text-xs mt-1">{errors.username[0]}</p>}
          </div>

          <div className="mb-6">
            <label htmlFor="password" className="block text-sm font-medium text-gray-700">Password</label>
            <input 
              id="password"
              type="password" 
              value={password} 
              onChange={e => setPassword(e.target.value)} 
              required 
              // dj-rest-auth返回的密码错误键名是password1
              className={clsx("form-input mt-1 block w-full rounded-md shadow-sm", errors.password1 ? "border-red-500" : "border-gray-300")}
            />
            {/* 所以我们在这里检查errors.password1 */}
            {errors.password1 && (
                <ul className="list-disc list-inside text-red-500 text-xs mt-1">
                    {errors.password1.map((err, index) => <li key={index}>{err}</li>)}
                </ul>
            )}
          </div>

          <div className="mb-6">
            <label htmlFor="password2" className="block text-sm font-medium text-gray-700">Confirm Password</label>
            <input 
              id="password2"
              type="password" 
              value={password2} 
              onChange={e => setPassword2(e.target.value)} 
              required 
              className={clsx("form-input mt-1 block w-full rounded-md shadow-sm", errors.password2 ? "border-red-500" : "border-gray-300")}
            />
            {errors.password2 && <p className="text-red-500 text-xs mt-1">{errors.password2[0]}</p>}
          </div>

          <button 
            type="submit" 
            disabled={isSubmitting}
            className="w-full bg-gray-800 text-white py-2 rounded-md hover:bg-gray-900 transition-colors disabled:bg-gray-400"
          >
            {isSubmitting ? 'Signing Up...' : 'Sign Up'}
          </button>
        </form>
        <p className="text-center text-sm text-gray-600 mt-4">
          Already have an account? <Link to="/login" className="font-medium text-blue-600 hover:underline">Log in</Link>
        </p>
      </div>
    </div>
  );
};

export default RegisterPage;