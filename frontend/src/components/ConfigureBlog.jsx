// src/components/ConfigureBlog.jsx

import React, { useState, useEffect, useRef } from 'react';
import { SparklesIcon, PlusIcon, TagIcon, PencilSquareIcon, TrashIcon, QuestionMarkCircleIcon } from '@heroicons/react/24/outline';
import clsx from 'clsx';
import TemplateEditorModal from './TemplateEditorModal'; // 导入编辑器弹窗

// 这个组件现在是受控的，接收 presets 数据和 onPresetsChange 更新函数作为 props
const ConfigureBlog = ({
  presets = [],
  onPresetsChange,
  selectedPresetId,
  onPresetSelect,
  disabled = false
}) => {
  // --- 内部UI状态管理 ---
  const [editingId, setEditingId] = useState(null);
  const [editText, setEditText] = useState("");
  const [confirmingDeleteId, setConfirmingDeleteId] = useState(null);
  const inputRef = useRef(null);

  // --- 弹窗相关的State ---
  const [isEditorOpen, setIsEditorOpen] = useState(false);
  const [editingPreset, setEditingPreset] = useState(null);

  // 当进入编辑模式时，自动聚焦到输入框
  useEffect(() => {
    if (editingId !== null && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [editingId]);

  // --- 事件处理器 ---

  const handleStartEditing = (preset) => {
    if (preset.isDefault || disabled) return;
    setConfirmingDeleteId(null);
    setEditingId(preset.id);
    setEditText(preset.name);
  };

  const handleSaveName = () => {
    if (editingId === null) return;
    const updatedPresets = presets.map(p =>
      p.id === editingId ? { ...p, name: editText.trim() || "Untitled Preset" } : p
    );
    onPresetsChange(updatedPresets);
    setEditingId(null);
    setEditText("");
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') handleSaveName();
    else if (e.key === 'Escape') { setEditingId(null); setEditText(""); }
  };

  const handleAddPreset = () => {
    if (disabled) return;
    setConfirmingDeleteId(null);
    const newId = Date.now(); // 使用时间戳作为临时的、唯一的key
    const newPreset = { id: newId, name: 'Untitled Preset', isDefault: false, template: [] };
    onPresetsChange([...presets, newPreset]);
    handleStartEditing(newPreset);
  };

  const handleDeleteClick = (presetId) => {
    if (disabled) return;
    if (confirmingDeleteId === presetId) {
      onPresetsChange(presets.filter(p => p.id !== presetId));
      setConfirmingDeleteId(null);
    } else {
      setEditingId(null);
      setConfirmingDeleteId(presetId);
    }
  };

  const handleEditPreset = (preset) => {
    setEditingPreset(preset);
    setIsEditorOpen(true);
  };

  const handleTemplateChange = (updatedTemplate) => {
    const newPresets = presets.map(p =>
      p.id === editingPreset.id ? { ...p, template: updatedTemplate } : p
    );
    onPresetsChange(newPresets);
    // 保持弹窗内的preset数据也是最新的
    setEditingPreset(prev => ({ ...prev, template: updatedTemplate }));
  };

  return (
    <>
      <div
        className={clsx("space-y-4", { "opacity-50 pointer-events-none": disabled })}
      >
        <h2 className="text-xl font-bold text-gray-900">Choose a Template</h2>
        <p className="text-sm text-gray-500 mb-6">Select a template preset to start generating your AI summary.</p>

        <fieldset className="space-y-3">
          <legend className="sr-only">Blog Presets</legend>
          {presets.map((preset) => (
            <div key={preset.id} className="flex items-center gap-x-3">
              {/* 选择按钮 */}
              <input
                id={`preset-${preset.id}`}
                name="preset-selection"
                type="radio"
                checked={selectedPresetId === preset.id}
                onChange={() => onPresetSelect(preset.id)}
                className="h-4 w-4 text-gray-800 border-gray-300 focus:ring-gray-700"
              />
              {/* 预设卡片 */}
              <div className="flex-grow flex items-center justify-between p-3 bg-slate-50 rounded-md border border-slate-200 min-h-[50px]">
                <div className="flex items-center gap-x-3" onDoubleClick={() => handleStartEditing(preset)}>
                  {editingId === preset.id ? (
                    <input ref={inputRef} type="text" value={editText} onChange={(e) => setEditText(e.target.value)} onBlur={handleSaveName} onKeyDown={handleKeyDown} className="form-input text-sm p-1 w-full border-gray-300 rounded-md shadow-sm focus:border-gray-800 focus:ring-gray-800" />
                  ) : (
                    <>
                      {preset.isDefault ?
                        <SparklesIcon className="h-5 w-5 text-purple-500 flex-shrink-0" /> :
                        <TagIcon className="h-5 w-5 text-gray-400 flex-shrink-0" />}
                      <span className="font-medium text-gray-700">{preset.name}</span>
                    </>
                  )}
                </div>
                <div className="flex items-center gap-x-3 flex-shrink-0">
                  {preset.isDefault ? (
                    <span className="text-xs text-gray-500">default template tailored to paper type</span>
                  ) : (
                    <>
                      <button onClick={() => handleEditPreset(preset)} className="text-xs font-semibold text-slate-600 bg-slate-200 hover:bg-slate-300 px-3 py-1 rounded-md transition-colors">Edit</button>
                      <button
                        onClick={(e) => { e.stopPropagation(); handleDeleteClick(preset.id); }}
                        className={clsx("text-xs font-semibold w-28 text-center px-3 py-1 rounded-md transition-colors",
                          confirmingDeleteId === preset.id ? "bg-red-500 text-white hover:bg-red-600" : "bg-transparent text-gray-500 hover:bg-red-100 hover:text-red-700"
                        )}
                      >
                        {confirmingDeleteId === preset.id ? 'Confirm Remove?' : 'Remove'}
                      </button>
                    </>
                  )}
                </div>
              </div>
            </div>
          ))}
        </fieldset>

        <button
          onClick={handleAddPreset}
          className="w-full flex items-center justify-center gap-x-2 p-3 text-sm font-medium text-gray-600 border-2 border-dashed border-slate-300 rounded-md hover:border-slate-400 hover:text-gray-800 transition-colors"
        >
          <PlusIcon className="h-5 w-5" />
          Add Preset
        </button>
      </div>

      {/* --- 弹窗组件在这里被渲染和控制 --- */}
      <TemplateEditorModal
        isOpen={isEditorOpen}
        onClose={() => setIsEditorOpen(false)}
        preset={editingPreset}
        onTemplateChange={handleTemplateChange}
      />
    </>
  );
};

export default ConfigureBlog;