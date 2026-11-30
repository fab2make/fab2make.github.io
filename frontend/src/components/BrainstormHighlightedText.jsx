import React from 'react';

const BrainstormHighlightedText = ({ text }) => {
  if (!text) {
    return null;
  }

  // 使用正则表达式按双引号内容分割字符串，并保留分隔符（即带引号的内容）
  const parts = text.split(/(".*?")/g);

  return (
    <span>
      {parts.map((part, index) => {
        // 检查这部分是否以双引号开头和结尾
        if (part.startsWith('"') && part.endsWith('"')) {
          return (
            // 使用带有样式的标签来渲染它，保留双引号
            <strong key={index} className="bg-amber-200 px-1 rounded-sm font-semibold">
              {part}
            </strong>
          );
        }
        // 否则，直接渲染为普通文本
        return part;
      })}
    </span>
  );
};

export default BrainstormHighlightedText;