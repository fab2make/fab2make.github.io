// src/components/TagSelector.jsx
import React from 'react';
import clsx from 'clsx';

const TagSelector = ({ availableTags, selectedTags, onTagToggle }) => {
  return (
    <div className="flex flex-wrap gap-2">
      {availableTags.map(tag => {
        const isSelected = selectedTags.includes(tag);
        return (
          <button
            key={tag}
            onClick={() => onTagToggle(tag)}
            className={clsx(
              'px-3 py-1 text-sm font-medium border transition-colors',
              {
                'bg-gray-900 text-white border-gray-900': isSelected, // 选中时：黑底白字
                'bg-white text-gray-700 border-gray-300 hover:bg-gray-100': !isSelected, // 未选中时
              }
            )}
          >
            {tag}
          </button>
        );
      })}
    </div>
  );
};

export default TagSelector;