// src/components/SearchBar.jsx

import React, { useState, useRef, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { MagnifyingGlassIcon, LightBulbIcon, FunnelIcon, ChevronDownIcon, RectangleStackIcon, QuestionMarkCircleIcon, XMarkIcon, ArrowPathIcon } from '@heroicons/react/24/outline';
import clsx from 'clsx';
import BrainstormHighlightedText from './BrainstormHighlightedText';

const filterData = {
    "Domain": [
        "Tangible User Interface",
        "Smart Textiles",
        "Wearable Technology",
        "Shape-Changing Interface",
        "Sustainable Design",
        "Robotic",
        "Assistive Technology",
        "Bio-Fabrication",
        "3D Printing",
        "Data Physicalization",
        "Interactive Fabrication",
        "Printed Electronics"
    ],
    "Fabrication Technique": [
        "3D Printing",
        "Laser Cutting",
        "Casting & Molding",
        "Sewing",
        "Weaving",
        "Knitting",
        "CNC",
        "Inkjet Printing",
        "Vinyl Cutting",
        "Screen Printing",
        "Heat Sealing",
        "Embroidery",
        "Woodworking"
    ],
    "Equipment": [
        "3D Printer",
        "Laser Cutter",
        "Sewing Machine",
        "Vinyl Cutter",
        "CNC",
        "Inkjet Printer",
        "Embroidery Machine"
    ]
};

const SearchBar = ({
    searchTerm,
    onSearchChange,
    sortOptions,
    currentSort,
    onSortChange,
    onApplyFilters,
    onSearchSubmit,
    isAiSearchEnabled,
    onAiSearchToggle,
    activeFilters, // <-- 接收当前已应用的筛选器
    onClearFilters,
}) => {
    const { user, fetchBrainstormSuggestion, isBrainstorming, brainstormResult, clearBrainstormResult } = useAuth();
    const [isFilterOpen, setIsFilterOpen] = useState(false);
    const [isSortOpen, setIsSortOpen] = useState(false);
    // 这个内部state现在只用于用户在点击“Apply”之前，临时勾选的选项
    const [selectedFilters, setSelectedFilters] = useState(activeFilters);

    const filterRef = useRef(null);
    const sortRef = useRef(null);

    // 【关键修正2/2】: 当筛选器面板打开时，将外部应用的筛选状态同步到面板的勾选状态
    useEffect(() => {
        if (isFilterOpen) {
            // 使用 deep copy 来避免引用问题
            setSelectedFilters(JSON.parse(JSON.stringify(activeFilters)));
        }
    }, [isFilterOpen, activeFilters]);

    useEffect(() => {
        const handleClickOutside = (event) => {
            if (filterRef.current && !filterRef.current.contains(event.target)) {
                setIsFilterOpen(false);
            }
            if (sortRef.current && !sortRef.current.contains(event.target)) {
                setIsSortOpen(false);
            }
        };
        document.addEventListener("mousedown", handleClickOutside);
        return () => document.removeEventListener("mousedown", handleClickOutside);
    }, []);

    // 清理函数，确保在组件卸载时清除Brainstorm结果
    useEffect(() => {
        // Cleanup function to clear results when component unmounts or user navigates away
        return () => {
            clearBrainstormResult();
        };
    }, [clearBrainstormResult]);

    const handleBrainstormClick = () => {
        if (searchTerm && !isBrainstorming) {
            fetchBrainstormSuggestion(searchTerm);
        }
    };


    const handleSubmit = (event) => {
        event.preventDefault();
        onSearchSubmit();
    };

    const handleCheckboxChange = (category, value) => {
        const newSelection = { ...selectedFilters };
        if (!newSelection[category]) newSelection[category] = [];

        if (newSelection[category].includes(value)) {
            newSelection[category] = newSelection[category].filter(item => item !== value);
        } else {
            newSelection[category].push(value);
        }
        setSelectedFilters(newSelection);
    };

    const handleApplyClick = () => {
        // 【关键修正】：直接将内部的、带有原始键名("Domain", "Fabrication Technique")的状态传递给父组件
        onApplyFilters(selectedFilters);
        setIsFilterOpen(false);
    };

    const handleClearClick = () => {
        setSelectedFilters({}); // 清空内部的临时选择状态
        onClearFilters();     // 调用父组件的函数来清空已应用的筛选并重新搜索
        setIsFilterOpen(false); // 操作后关闭筛选器
    };


    const handleSortOptionClick = (value) => {
        onSortChange(value);
        setIsSortOpen(false);
    };

    const currentSortLabel = sortOptions.find(option => option.value === currentSort)?.label || '';
    const polishedSearchPlaceholder = isAiSearchEnabled
        ? "Describe what you want to build or are interested in..."
        : "Search for topics, research ideas, organizations, or papers...";

    return (
        <header className="sticky top-0 z-50 bg-slate-50/80 backdrop-blur-md px-6 md:px-8 py-4 border-b border-slate-200">
            <div className="flex flex-col gap-y-3">
                <form onSubmit={handleSubmit}>
                    <div className="relative">
                        <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
                            <MagnifyingGlassIcon className="h-5 w-5 text-gray-400" />
                        </div>
                        <input
                            type="text"
                            name="search"
                            id="search"
                            className="form-input block w-full bg-white p-3 rounded-full border-slate-300 border pl-10 shadow-sm focus:border-gray-800 focus:ring-gray-800 sm:text-sm"
                            placeholder={polishedSearchPlaceholder}
                            value={searchTerm}
                            onChange={onSearchChange}
                        />
                    </div>
                </form>

                <div className="flex justify-between items-center px-1">
                    <div className="flex items-center gap-x-3">
                        {user && (
                            <>
                                <div className="relative group">
                                    <button
                                        type="button" // Important for forms
                                        onClick={handleBrainstormClick}
                                        className="flex items-center gap-x-2 px-3 py-1 border-slate-300 border text-slate-800 text-sm rounded-full transition-colors disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:bg-transparent disabled:hover:text-slate-800 hover:bg-gray-800 hover:text-white"
                                        disabled={!searchTerm || isBrainstorming} // Disable when no text or loading
                                    >
                                        {isBrainstorming ? (
                                            <ArrowPathIcon className="h-4 w-4 animate-spin" />
                                        ) : (
                                            <LightBulbIcon className="h-4 w-4" />
                                        )}
                                        {isBrainstorming ? "Generating..." : "Brainstorm what to search"}
                                    </button>
                                    {!searchTerm && (
                                        <div className="absolute top-full mt-2 w-64 p-2 text-xs text-white bg-gray-800 rounded-md text-center opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none">
                                            Start typing in the search bar to enable AI Brainstorm
                                        </div>
                                    )}
                                </div>
                                <div className="flex items-center gap-x-2">
                                    <label htmlFor="ai-search-toggle" className="text-sm font-medium text-gray-600">AI Search</label>
                                    <button
                                        type="button"
                                        role="switch"
                                        aria-checked={isAiSearchEnabled}
                                        onClick={onAiSearchToggle} // 4. 调用从props传入的函数
                                        className={clsx('relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-gray-800 focus:ring-offset-2', isAiSearchEnabled ? 'bg-gray-800' : 'bg-gray-200')}
                                    >
                                        <span aria-hidden="true" className={clsx('pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out', isAiSearchEnabled ? 'translate-x-5' : 'translate-x-0')} />
                                    </button>
                                    <div className="relative group flex items-center">
                                        <QuestionMarkCircleIcon className="h-5 w-5 text-gray-400 cursor-help" />
                                        <div className="absolute top-full mt-2 w-48 p-2 text-xs text-white bg-gray-800 rounded-md text-center opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none">
                                            AI-powered semantic-based search
                                        </div>
                                    </div>
                                </div>
                            </>
                        )}
                    </div>

                    <div className="flex items-center gap-x-2">
                        <div className="relative" ref={sortRef}>
                            <button onClick={() => setIsSortOpen(!isSortOpen)} className="flex items-center gap-x-2 px-4 py-2 border-slate-300 border text-slate-800 text-sm font-medium rounded-md hover:bg-gray-200 transition-colors w-full justify-between">
                                <RectangleStackIcon className="h-4 w-4" />
                                <span>Sort by{currentSortLabel && <>: <span className="font-semibold">{currentSortLabel}</span></>}</span>
                                <ChevronDownIcon className={`h-4 w-4 transition-transform ${isSortOpen ? 'rotate-180' : ''}`} />
                            </button>
                            {isSortOpen && (
                                <div className="absolute right-0 mt-2 w-48 bg-white border border-slate-300 rounded-lg shadow-lg z-20 py-1">
                                    {sortOptions.map(option => (
                                        <button key={option.value} onClick={() => handleSortOptionClick(option.value)} className={clsx("w-full text-left px-4 py-2 text-sm", currentSort === option.value ? "bg-gray-800 text-white" : "text-gray-700 hover:bg-slate-100")}>{option.label}</button>
                                    ))}
                                </div>
                            )}
                        </div>
                        <div className="relative" ref={filterRef}>
                            <button onClick={() => setIsFilterOpen(!isFilterOpen)} className="flex items-center gap-x-2 px-4 py-2 border-slate-300 border text-slate-800 text-sm font-medium rounded-md hover:bg-gray-200 transition-colors">
                                <FunnelIcon className="h-4 w-4" />
                                <span>Filter</span>
                                <ChevronDownIcon className={`h-4 w-4 transition-transform ${isFilterOpen ? 'rotate-180' : ''}`} />
                            </button>
                            {isFilterOpen && (
                                <div className="absolute right-0 mt-2 w-80 bg-white border border-slate-300 rounded-lg shadow-lg p-4 z-20">
                                    {/* <h3 className="font-semibold text-gray-900 mb-4">Filter by Keywords</h3> */}
                                    <div className="space-y-4 max-h-60 overflow-y-auto pr-2">
                                        {Object.entries(filterData).map(([category, values]) => (
                                            <div key={category}>
                                                <h4 className="font-medium text-sm text-gray-700 mb-2">{category}</h4>
                                                <div className="space-y-1">
                                                    {values.map(value => (
                                                        <label key={value} className="flex items-center">
                                                            <input type="checkbox" className="form-checkbox h-4 w-4 rounded text-gray-800 border-gray-300 focus:ring-gray-700" checked={selectedFilters[category]?.includes(value) || false} onChange={() => handleCheckboxChange(category, value)} />
                                                            <span className="ml-3 text-sm text-gray-600">{value}</span>
                                                        </label>
                                                    ))}
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                    <div className="mt-6 border-t pt-4 flex justify-end gap-x-2">
                                        {/* --- ↓↓↓ 新增“Clear”按钮，并用gap-x-2来增加间距 ↓↓↓ --- */}
                                        <button
                                            onClick={handleClearClick}
                                            className="px-4 py-2 bg-white text-gray-700 text-sm font-medium rounded-md border border-gray-300 hover:bg-gray-50"
                                        >
                                            Clear
                                        </button>
                                        <button
                                            onClick={handleApplyClick}
                                            className="px-4 py-2 bg-gray-800 text-white text-sm font-semibold rounded-md hover:bg-gray-900"
                                        >
                                            Apply
                                        </button>
                                    </div>
                                </div>
                            )}
                        </div>
                    </div>
                </div>

                {/* brainstorm result panel */}
                {(isBrainstorming || brainstormResult) && (
                    <div className="mt-2 relative bg-slate-100 border border-slate-200 rounded-lg p-4 animate-fade-in-down">
                       <button 
                           onClick={clearBrainstormResult}
                           className="absolute top-2 right-2 p-1 text-slate-400 hover:text-slate-600 hover:bg-slate-200 rounded-full"
                           aria-label="Close suggestion"
                       >
                           <XMarkIcon className="h-5 w-5" />
                       </button>

                       <h4 className="text-sm font-semibold text-slate-800 mb-2 flex items-center gap-2">
                           <LightBulbIcon className="h-5 w-5 text-amber-500"/>
                           AI-Generated Search Suggestions
                       </h4>
                       
                       {isBrainstorming && (
                           <div className="text-sm text-slate-600">
                               <p>Analyzing your query... Please wait.</p>
                           </div>
                       )}

                       {brainstormResult && !isBrainstorming && (
                           <div className="text-sm text-slate-700 whitespace-pre-wrap font-mono prose prose-sm max-w-none">
                               <BrainstormHighlightedText text={brainstormResult} />
                           </div>
                       )}
                    </div>
                )}
            </div>
        </header>
    );
};

export default SearchBar;