// src/components/TemplateEditorModal.jsx

import React from 'react';
import Modal from './Modal';
import { DndContext, closestCenter, PointerSensor, useSensor, useSensors } from '@dnd-kit/core';
import { SortableContext, useSortable, arrayMove, verticalListSortingStrategy } from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import { TrashIcon } from '@heroicons/react/24/outline';
import { Bars3Icon } from '@heroicons/react/24/solid';

// 可拖拽的组件卡片
const SortableItem = ({ id, content, onLevelChange, onRemove }) => {

  const { attributes, listeners, setNodeRef, transform, transition } = useSortable({ id });
  const style = { transform: CSS.Transform.toString(transform), transition };
  
  const levels = ["Concise", "Standard", "Detailed"];

  return (
    <div ref={setNodeRef} style={style} className="bg-white border border-slate-200 p-4 rounded-md touch-none flex justify-between items-center shadow-sm">
      <div className="flex items-center gap-x-3">
        <button {...attributes} {...listeners} className="cursor-grab text-gray-400 hover:text-gray-600">
          <Bars3Icon className="h-5 w-5"/>
        </button>
        <div>
            <span className="font-medium text-gray-800">{content.name}</span>
            {content.description && <p className="text-xs text-gray-500">{content.description}</p>}
        </div>
      </div>
      <div className="flex items-center gap-x-4">
        {/* 滑块变成Dropdown Menu */}
        <select 
          value={content.level}
          onChange={(e) => onLevelChange(id, parseInt(e.target.value, 10))}
          className="form-select rounded-md border-gray-300 shadow-sm text-sm focus:border-gray-800 focus:ring-gray-800"
          onClick={(e) => e.stopPropagation()} // 防止点击下拉菜单时触发拖拽
        >
          {levels.map((level, index) => (
            <option key={index} value={index}>{level}</option>
          ))}
        </select>
        {/* 添加Remove按钮 */}
        <button onClick={() => onRemove(id)} className="p-1 text-gray-400 hover:text-red-500">
            <TrashIcon className="h-5 w-5" />
        </button>
      </div>
    </div>
  );
};


const TemplateEditorModal = ({ isOpen, onClose, preset, onTemplateChange }) => {
  // 补全所有Component
  const initialLibraryItems = [
    { id: 'application', name: 'Application', description: 'The application scenarios of this technique.', level: 2 },
    { id: 'problem_opportunity', name: 'Problem/Opportunity Space', description: 'What problem it solved/What new opportunities it enables?', level: 2 },
    // { id: 'bg', name: 'Background context', description: 'Provide context for the work...', level: 2 },
    { id: 'method', name: 'Method', description: 'The fabrication method.', level: 2 },
    { id: 'related_work', name: 'Related Works', description: 'Related/similar works.', level: 2 },
    // { id: 'bom', name: 'BOM', description: 'Bill of Materials...', level: 2 },
    { id: 'future_work', name: 'Future Work', description: 'The future directions of this technique.', level: 2 },
    { id: 'evaluation', name: 'Evaluation', description: 'Evaluations of the technique.', level: 2 },
  ];
  
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 5 } }));

  const handleDragEnd = (event) => {
    const { active, over } = event;
    if (over && active.id !== over.id) {
        const oldIndex = preset.template.findIndex(item => item.id === active.id);
        const newIndex = preset.template.findIndex(item => item.id === over.id);
        onTemplateChange(arrayMove(preset.template, oldIndex, newIndex));
    }
  };
  
  const handleLevelChange = (itemId, newLevel) => {
      const updatedTemplate = preset.template.map(item => 
          item.id === itemId ? {...item, level: newLevel} : item
      );
      onTemplateChange(updatedTemplate);
  };
  
  const addToTemplate = (itemToAdd) => {
      onTemplateChange([...preset.template, {...itemToAdd}]);
  };

  const removeFromTemplate = (itemIdToRemove) => {
      onTemplateChange(preset.template.filter(item => item.id !== itemIdToRemove));
  };
  
  const isItemInTemplate = (itemId) => preset.template.some(item => item.id === itemId);

  if (!preset) return null;

  return (
    <Modal isOpen={isOpen} onClose={onClose}>
      <div className="p-8 bg-slate-50 max-h-[90vh] overflow-y-auto rounded-2xl">
        <h2 className="text-2xl font-bold mb-1">Editing Preset: {preset.name}</h2>
        <p className="text-sm text-gray-500 mb-8">Drag components from the library to the template, or click to add.</p>
        
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          {/* 左侧组件库 */}
          <div className="col-span-1 border-r pr-8">
            <h3 className="font-semibold mb-4 text-gray-700">Component Library</h3>
            <div className="space-y-2">
              {initialLibraryItems.map(item => (
                <button 
                  key={item.id}
                  onClick={() => addToTemplate(item)}
                  disabled={isItemInTemplate(item.id)}
                  className="w-full text-left p-3 border rounded-md bg-white disabled:bg-slate-200 disabled:text-slate-400 disabled:cursor-not-allowed hover:bg-slate-100 hover:border-slate-300 transition-colors"
                >
                  {item.name}
                </button>
              ))}
            </div>
          </div>

          {/* 右侧模板编辑区 */}
          <div className="col-span-2">
            <h3 className="font-semibold mb-4 text-gray-700">Template Content</h3>
            <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
              <SortableContext items={preset.template.map(i => i.id)} strategy={verticalListSortingStrategy}>
                <div className="space-y-3 min-h-[200px]">
                  {preset.template.map(item => (
                    <SortableItem key={item.id} id={item.id} content={item} onLevelChange={handleLevelChange} onRemove={removeFromTemplate} />
                    ))}
                </div>
              </SortableContext>
            </DndContext>
          </div>
        </div>
      </div>
    </Modal>
  );
};
export default TemplateEditorModal;