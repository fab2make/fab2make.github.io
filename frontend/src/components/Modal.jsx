// src/components/Modal.jsx
import React from 'react';
import ReactDOM from 'react-dom';

const Modal = ({ isOpen, onClose, children }) => {
  if (!isOpen) return null;

  return ReactDOM.createPortal(
    // 背景遮罩，点击时关闭
    <div 
      onClick={onClose} 
      className="fixed inset-0 bg-black/50 z-40 flex items-center justify-center"
    >
      {/* 弹窗内容，阻止点击事件冒泡到遮罩上 */}
      <div 
        onClick={(e) => e.stopPropagation()} 
        className="bg-white rounded-lg shadow-xl w-full max-w-4xl"
      >
        {children}
      </div>
    </div>,
    document.body // 将弹窗渲染到body的顶层
  );
};

export default Modal;