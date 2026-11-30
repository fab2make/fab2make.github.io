// src/components/AccordionButton.jsx
import React from 'react';
import clsx from 'clsx';

const AccordionButton = ({ title, isActive, onClick }) => {
  return (
    <button
      onClick={onClick}
      className={clsx(
        'w-full flex justify-between items-center p-3 text-sm transition-colors duration-200 focus:outline-none',
        // 根据isActive状态，动态地改变背景色和文字颜色
        {
          'bg-slate-100 text-slate-800 font-semibold': isActive, // 激活时的样式：深一点的背景色
          'bg-white text-gray-500 font-medium hover:bg-slate-50': !isActive, // 未激活时的样式
        }
      )}
    >
      <span>{title}</span>
      {/* 恢复为向下的小箭头图标 */}
      <svg
        className={`w-4 h-4 text-gray-400 transition-transform duration-200 ${isActive ? 'rotate-180' : ''}`}
        fill="none"
        viewBox="0 0 24 24"
        stroke="currentColor"
        strokeWidth={2}
      >
        <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
      </svg>
    </button>
  );
};

export default AccordionButton;