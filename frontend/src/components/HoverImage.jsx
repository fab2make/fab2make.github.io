// src/components/HoverImage.jsx

import React, { useState, useRef, useEffect } from 'react';

const HoverImage = ({ src, caption }) => {
  const [isHovered, setIsHovered] = useState(false);
  const [dimensions, setDimensions] = useState({ width: 0, height: 0 });
  
  const imageRef = useRef(null);

  const handleLoad = () => {
    requestAnimationFrame(() => {
        if (imageRef.current) {
            setDimensions({
                width: imageRef.current.naturalWidth,
                height: imageRef.current.naturalHeight,
            });
        }
    });
  };

  const initialHeight = 210; // h-48
  const initialWidth = initialHeight/3*4;  // 4:3 ratio
  const initialAspectRatio = initialWidth / initialHeight;

  let isLandscape = false;
  let hoverStyle = {};
  
  if (dimensions.width > 0) {
    const originalAspectRatio = dimensions.width / dimensions.height;
    if (originalAspectRatio > initialAspectRatio + 0.01) {
      isLandscape = true;
      hoverStyle = {
        height: `${initialHeight}px`,
        width: `${initialHeight * originalAspectRatio}px`,
      };
    } else {
      isLandscape = false;
      hoverStyle = {
        width: `${initialWidth}px`,
        height: `${initialWidth / originalAspectRatio}px`,
      };
    }
  }

  if (isLandscape) {
    // 渲染“推开式”动效
    return (
      <div 
        className="flex-none flex-shrink-0 flex flex-col items-center"
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
      >
        <div
          className="relative overflow-hidden bg-gray-200 transition-all duration-300 ease-in-out"
          style={{
            height: `${initialHeight}px`,
            width: isHovered ? `${hoverStyle.width}` : `${initialWidth}px`,
          }}
        >
          <img
            ref={imageRef}
            src={src}
            alt={caption || 'Paper image'}
            onLoad={handleLoad}
            className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 h-full max-w-none"
          />
        </div>
        <p className="mt-2 text-sm text-center text-gray-600" style={{width: `${initialWidth}px`}}>{caption}</p>
      </div>
    );
  } else {
    // 渲染“弹出式”动效
    return (
      <div 
        className="relative flex-shrink-0 flex flex-col items-center"
        style={{ width: `${initialWidth}px`, height: `${initialHeight}px` }} 
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
      >
        <div
          className={`
            absolute top-0 left-1/2 bg-gray-200 overflow-hidden 
            transform -translate-x-1/2 
            transition-all duration-300 ease-in-out
            ${isHovered ? 'z-10 ' : 'z-0'}
          `}
          style={isHovered ? hoverStyle : { width: `${initialWidth}px`, height: `${initialHeight}px` }}
        >
          <img
            ref={imageRef}
            src={src}
            alt={caption || 'Paper image'}
            onLoad={handleLoad}
            // --- ↓↓↓ 这是关键的修正点 ↓↓↓ ---
            className="w-full h-full object-cover" 
            // --- ↑↑↑ 这是关键的修正点 ↑↑↑ ---
          />
        </div>
        <p 
            className="absolute text-sm text-center text-gray-600"
            style={{ top: `${initialHeight + 8}px`, width: `${initialWidth}px` }}
         >
            {caption}
         </p>
      </div>
    );
  }
};

export default HoverImage;