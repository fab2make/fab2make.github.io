// src/hooks/useImageAspectRatio.js

import { useState, useEffect } from 'react';

const useImageAspectRatio = (imageUrl) => {
  const [aspectRatio, setAspectRatio] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    // 每次 imageUrl 变化时，重置状态
    setIsLoading(true);
    setAspectRatio(null);

    if (!imageUrl) {
      setIsLoading(false);
      return;
    }

    const img = new Image();
    img.src = imageUrl;

    const handleLoad = () => {
      if (img.naturalWidth && img.naturalHeight) {
        setAspectRatio(img.naturalWidth / img.naturalHeight);
      }
      setIsLoading(false);
    };

    const handleError = () => {
      console.error("Failed to load image for aspect ratio calculation:", imageUrl);
      setIsLoading(false);
    };

    img.addEventListener('load', handleLoad);
    img.addEventListener('error', handleError);

    // 清理函数：在组件卸载或imageUrl变化时，移除事件监听器
    return () => {
      img.removeEventListener('load', handleLoad);
      img.removeEventListener('error', handleError);
    };
  }, [imageUrl]); // 依赖项是 imageUrl

  return { aspectRatio, isLoading };
};

export default useImageAspectRatio;