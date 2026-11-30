// src/components/PdfOutline.jsx
import React from 'react';
import './PdfOutline.css';

// 这是一个递归组件，可以处理多层级的目录
function PdfOutline({ items, onItemClick }) {
  if (!items || items.length === 0) {
    return <p>This document has no outline.</p>;
  }

  return (
    <ul className="outline-list">
      {items.map((item, index) => (
        <li key={index} className="outline-item">
          <a onClick={() => onItemClick(item)}>{item.title}</a>
          {/* 如果有子目录，就递归调用自身来渲染 */}
          {item.items && item.items.length > 0 && (
            <PdfOutline items={item.items} onItemClick={onItemClick} />
          )}
        </li>
      ))}
    </ul>
  );
}

export default PdfOutline;