// src/components/ImageGallery.jsx

import React, { useState } from 'react';
import HoverImage from './HoverImage'; // 我们继续使用您喜欢的HoverImage组件
import { ChevronDownIcon, ChevronUpIcon, ChevronRightIcon, PhotoIcon } from '@heroicons/react/24/solid';

const ImageGallery = ({ images }) => {
  // 1. 新增一个state来管理折叠/展开状态，默认为折叠 (true)
  const [isCollapsed, setIsCollapsed] = useState(true);

  // 如果没有图片数据，或者列表为空，则不渲染任何内容
  if (!images || images.length === 0) {
    return null;
  }

  // 切换折叠状态的函数
  const toggleCollapse = () => {
    setIsCollapsed(prev => !prev);
  };

  return (
    // 使用 details 和 summary HTML标签，这是一种语义化且无障碍的折叠面板实现方式
    // open 属性由我们的 isCollapsed state 控制
    <details className="group" open={!isCollapsed}>
      {/* 2. 这是用户看到的可点击的标题 */}
      <summary
        className="flex items-center cursor-pointer list-none p-2 -mx-2 rounded-md hover:bg-slate-100 focus:outline-none w-fit"
        onClick={(e) => {
          e.preventDefault(); // 阻止 details 标签的默认行为，完全由React State控制
          toggleCollapse();
        }}
      >
        
        <PhotoIcon className="h-5 w-5 text-gray-500 group-hover:text-gray-800 mr-3" />

        <span className="font-medium text-base text-gray-600 group-hover:text-gray-900 pr-4">
          Image Gallery ({images.length} images)
        </span>

        {isCollapsed ? (
          <ChevronDownIcon className="h-5 w-5 text-gray-500 group-hover:text-gray-800" />
        ) : (
          <ChevronUpIcon className="h-5 w-5 text-gray-500 group-hover:text-gray-800" />
        )}
      </summary>

      {/* 3. 这是只有在展开时才会显示的内容区域 */}
      <div className="mt-4 flex items-start overflow-x-auto space-x-4 py-4 -mx-6 px-6 scrollbar-thin scrollbar-thumb-gray-300 scrollbar-track-gray-100 scrollbar-thumb-rounded-full">
        {images.map((img, index) => {
          const imageUrl = img.url;
          const imageDescription = img.summary || img.figure || '';
          const figureId = img.figure || `gallery-image-${index}`;

          if (!imageUrl) {
            return null;
          }

          return (
            <HoverImage
              key={figureId}
              src={imageUrl}
              caption={imageDescription}
            />
          );
        })}
      </div>
    </details>
  );
};

export default ImageGallery;