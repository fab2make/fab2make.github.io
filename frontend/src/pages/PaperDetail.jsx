// src/pages/PaperDetail.jsx

import React, { useState, useEffect, useMemo } from 'react';
import { useParams, Link } from 'react-router-dom';
import axios from 'axios';
import { Document, Page } from 'react-pdf';
import CommentSection from '../components/CommentSection';
import AgentChat from '../components/AgentChat';
import ConfigureBlog from '../components/ConfigureBlog';
import { useAuth } from '../context/AuthContext';
import ReactMarkdown from 'react-markdown';


// --- CSS Imports for react-pdf ---
import 'react-pdf/dist/esm/Page/AnnotationLayer.css';
import 'react-pdf/dist/esm/Page/TextLayer.css';

import { API_BASE_URL } from '../config';
import clsx from 'clsx';

// TabPanel是一个可复用的UI组件，用于渲染标签页
const TabPanel = ({ tabs, activeTab, setActiveTab }) => (
  <div className="border-b border-gray-200">
    <nav className="-mb-px flex space-x-6" aria-label="Tabs">
      {tabs.map((tab) => (
        <button
          key={tab.name}
          onClick={() => setActiveTab(tab.name)}
          className={clsx(
            'whitespace-nowrap py-4 px-1 border-b-2 font-medium text-sm focus:outline-none',
            activeTab === tab.name
              ? 'border-gray-800 text-gray-900'
              : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
          )}
        >
          {tab.name}
        </button>
      ))}
    </nav>
  </div>
);

const ViewModeSwitch = ({ viewMode, setViewMode }) => {
  return (
    <div className="mb-4 pt-2 pb-2 flex justify-center sticky top-0 z-10 bg-gray-100/80 backdrop-blur-sm">
      <div className="inline-flex items-center bg-slate-200 p-1 rounded-full ">
        <button
          onClick={() => setViewMode('paper')}
          className={clsx(
            "px-4 py-1.5 text-sm font-semibold rounded-full transition-colors duration-200",
            viewMode === 'paper' ? 'bg-white text-slate-900 shadow' : 'text-slate-600 hover:bg-slate-300/50'
          )}
        >
          Paper
        </button>
        <button
          onClick={() => setViewMode('blog')}
          className={clsx(
            "px-4 py-1.5 text-sm font-semibold rounded-full transition-colors duration-200",
            viewMode === 'blog' ? 'bg-white text-slate-900 shadow' : 'text-slate-600 hover:bg-slate-300/50'
          )}
        >
          AI Summary
        </button>
      </div>
    </div>
  );
};


function PaperDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const [paper, setPaper] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [numPages, setNumPages] = useState(null);
  const [pdfUrl, setPdfUrl] = useState('');
  const [activeTab, setActiveTab] = useState('');

  const [chatMessages, setChatMessages] = useState([]);
  const [discussionComments, setDiscussionComments] = useState([]);
  const [remixComments, setRemixComments] = useState([]);

  const [viewMode, setViewMode] = useState('paper');

  const [blogPresets, setBlogPresets] = useState([
    { id: 0, name: 'System Default', isDefault: true, template: [] },
  ]);
  const [selectedPresetId, setSelectedPresetId] = useState(0);

  const [isGeneratingBlog, setIsGeneratingBlog] = useState(false);
  const [generatedBlogContent, setGeneratedBlogContent] = useState('');



  useEffect(() => {
    if (user && user.profile && user.profile.blog_presets) {
      const userPresets = user.profile.blog_presets;
      if (userPresets.length > 0) {
        setBlogPresets(userPresets);
        setSelectedPresetId(userPresets[0].id);
      } else {
        const defaultPresets = [{ id: 0, name: 'System Default', isDefault: true, template: [] }];
        setBlogPresets(defaultPresets);
        setSelectedPresetId(defaultPresets[0].id);
      }
    } else if (user) {
      const defaultPresets = [{ id: 0, name: 'System Default', isDefault: true, template: [] }];
      setBlogPresets(defaultPresets);
      setSelectedPresetId(defaultPresets[0].id);
    }
  }, [user]);

  useEffect(() => {
    const fetchPaper = async () => {
      try {
        setLoading(true);
        setError('');
        const response = await axios.get(`${API_BASE_URL}/api/papers/${id}/`);
        const paperData = response.data;
        setPaper(paperData);

        const metadata = paperData.raw_metadata || {};

        // --- ↓↓↓ 这是最关键的修正点 ↓↓↓ ---
        if (metadata['is_cc_4.0_license']) {
          // --- ↑↑↑ 修正结束 ↑↑↑ ---
          // CC-licensed papers ship a compressed PDF in the fab2make-data repo
          // (served by GitHub Pages); the API returns its absolute URL.
          setPdfUrl(paperData.pdf_url || '');
          setActiveTab('Agent Chat');
        } else {
          setActiveTab('Discussion');
        }

      } catch (err) {
        console.error("Failed to fetch paper details:", err);
        setError('Failed to fetch paper details.');
      } finally {
        setLoading(false);
      }
    };
    fetchPaper();
  }, [id]);

  const onDocumentLoadSuccess = ({ numPages }) => {
    setNumPages(numPages);
  };

  const pdfFile = useMemo(() => {
    if (!pdfUrl) return null;
    return { url: pdfUrl };
  }, [pdfUrl]);

  // handle blog generation (on "Next" button click)
  const handleBlogNext = async () => {
    if (selectedPresetId === null) {
      alert("Please select a preset first.");
      return;
    }
    const selectedPreset = blogPresets.find(p => p.id === selectedPresetId);
    if (selectedPreset) {
      setIsGeneratingBlog(true);
      setGeneratedBlogContent('');
      setError('');
      try {
        // 调用新的后端API
        const response = await axios.post(`${API_BASE_URL}/api/chat/generate-blog/`, {
          paper_id: id,
          preset: selectedPreset
        });
        setGeneratedBlogContent(response.data.blog_html);
      } catch (err) {
        console.error("Blog generation failed:", err);
        // 增强错误提示，如果后端返回了原始输出，可以帮助调试
        const errorMsg = err.response?.status === 429 && err.response.data?.error
          ? err.response.data.error
          : err.response?.data?.raw_output
          ? `Failed to render blog. Raw AI output: ${err.response.data.raw_output}`
          : "Failed to generate the blog post. Please try again.";
        setError(errorMsg);
        // 发生错误时，清空生成的内容，以便用户可以重试
        setGeneratedBlogContent('');
      } finally {
        setIsGeneratingBlog(false);
      }
    }
  };

  const renderPanelContent = () => {
    switch (activeTab) {
      case 'Agent Chat':
        return <AgentChat paperId={id} messages={chatMessages} setMessages={setChatMessages} />;
      case 'Discussion':
        return <CommentSection comments={discussionComments} setComments={setDiscussionComments} />;
      case 'Things I Made':
        return <CommentSection comments={remixComments} setComments={setRemixComments} />;
      default:
        return null;
    }
  };

  if (loading) return <div className="flex items-center justify-center h-full"><p className="text-gray-500">Loading details...</p></div>;
  if (error) return <div className="flex items-center justify-center h-full"><p className="text-red-500">{error}</p></div>;
  if (!paper) return <div className="flex items-center justify-center h-full"><p>Paper not found.</p></div>;

  const { raw_metadata } = paper;

  // --- ↓↓↓ 这是最关键的修正点 ↓↓↓ ---
  if (raw_metadata['is_cc_4.0_license']) {
    // --- ↑↑↑ 修正结束 ↑↑↑ ---
    const tabsWithChat = [{ name: 'Agent Chat' }, { name: 'Discussion' }, { name: 'Things I Made' }];

    return (
      <div className="flex h-screen bg-white">
        <div className="w-8/12 h-full overflow-y-auto bg-gray-100">
          {!paper.is_pictorial && (
            <ViewModeSwitch viewMode={viewMode} setViewMode={setViewMode} />
          )}
          {viewMode === 'paper' ? (
            <>
              {pdfFile && (
                <div className="max-w-[612px] mx-auto mb-3 px-1 flex items-center justify-between gap-3 text-xs text-slate-500">
                  <span>
                    {raw_metadata.license?.startsWith('http')
                      ? <a href={raw_metadata.license} target="_blank" rel="noopener noreferrer" className="hover:underline">CC license</a>
                      : (raw_metadata.license || 'Creative Commons license')}
                    {' · '}Republished (compressed) from{' '}
                    <a href={raw_metadata.doi_url} target="_blank" rel="noopener noreferrer" className="underline">{raw_metadata.doi_url}</a>
                  </span>
                  <a href={pdfUrl} target="_blank" rel="noopener noreferrer" className="shrink-0 font-semibold text-slate-700 hover:underline">
                    Download PDF
                  </a>
                </div>
              )}
              {pdfFile ? (
                <Document
                  file={pdfFile}
                  onLoadSuccess={onDocumentLoadSuccess}
                  loading="Loading PDF..."
                  error="Failed to load PDF."
                  className="flex flex-col items-center"
                >
                  {Array.from(new Array(numPages), (el, index) => (
                    <div key={`page_wrapper_${index + 1}`} className="mb-4 shadow-lg">
                      <Page pageNumber={index + 1} renderTextLayer={true} />
                    </div>
                  ))}
                </Document>
              ) : (
                <div className="max-w-3xl mx-auto p-6">
                  <div className="p-4 bg-white border border-slate-200 rounded-md flex items-center justify-between gap-4">
                    <p className="text-sm text-slate-600">The PDF is available from the publisher (open access).</p>
                    <a href={raw_metadata.doi_url} target="_blank" rel="noopener noreferrer"
                       className="shrink-0 px-3 py-1.5 text-sm font-semibold bg-gray-800 text-white rounded-md hover:bg-gray-900">
                      Open PDF
                    </a>
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="p-6 md:p-8 bg-white">
              {user ? (
                <>
                  {isGeneratingBlog ? (
                    <div className="text-center py-20">
                      <p className="text-gray-600 animate-pulse">Generating your blog post, this may take a moment...</p>
                    </div>
                  ) : generatedBlogContent ? (
                    <div>
                      {/* 1. 论文元数据展示区 */}
                      <div className="mb-8 pb-6 border-b">
                        <h1 className="text-3xl font-bold text-gray-900">{paper.raw_metadata.title}</h1>
                        <p className="text-slate-600 mt-2">
                          By: {paper.raw_metadata.author_details?.map(author => `${author.given_names} ${author.surname}`).join(', ') || 'Unknown Authors'}
                        </p>
                        {paper.raw_metadata?.Description?.version2_pitch && (
                          <p className="text-base mt-4 p-4 bg-slate-50 border-l-4 border-slate-400 text-slate-800 italic">
                            {paper.raw_metadata.Description.version2_pitch}
                          </p>
                        )}

                      </div>

                      {/* 2. 渲染后端生成的HTML */}
                      <article
                        className="prose prose-sm max-w-none"
                        dangerouslySetInnerHTML={{ __html: generatedBlogContent }}
                      />

                      {/* 3. 返回按钮 */}
                      <button
                        onClick={() => setGeneratedBlogContent('')}
                        className="mt-8 text-sm text-blue-600 hover:underline"
                      >
                        &larr; Back to configuration
                      </button>
                    </div>
                  ) : (
                    <>
                      <ConfigureBlog
                        presets={blogPresets}
                        onPresetsChange={setBlogPresets}
                        selectedPresetId={selectedPresetId}
                        onPresetSelect={setSelectedPresetId}
                      />
                      <div className="mt-6 flex justify-end">
                        <button
                          onClick={handleBlogNext}
                          className="px-6 py-2 bg-gray-800 text-white font-semibold rounded-md hover:bg-gray-900 transition-colors"
                        >
                          Next
                        </button>
                      </div>
                    </>
                  )}
                </>
              ) : (
                <div className="text-center p-8">
                  <p className="text-gray-600">
                    <Link to="/login" className="font-semibold text-blue-600 hover:underline">Please log in</Link> to configure and generate a blog post.
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
        <div className="w-4/12 h-full border-l border-gray-200 flex flex-col">
          <div className="px-4">
            <TabPanel tabs={tabsWithChat} activeTab={activeTab} setActiveTab={setActiveTab} />
          </div>
          <div className="flex-grow overflow-y-auto">
            {renderPanelContent()}
          </div>
        </div>
      </div>
    );
  } else {
    const tabsWithoutChat = [{ name: 'Discussion' }, { name: 'Remix' }];
    const authorString = raw_metadata.author_details?.map(author => `${author.given_names} ${author.surname}`).join(', ') || 'Unknown Authors';
    return (
      <div className="p-8 max-w-4xl mx-auto">
        <Link to="/" className="text-sm text-slate-600 hover:underline mb-4 inline-block">&larr; Back to Paper List</Link>
        <h1 className="text-3xl font-bold text-gray-900">{raw_metadata.title}</h1>
        <p className="text-slate-600 mt-2">
          By {authorString}
        </p>

        <p className="text-slate-500 mt-2">{raw_metadata.abstract}</p>
        <div className="mt-6 p-4 bg-yellow-50 border border-yellow-200 rounded-md">
          <p className="text-sm text-yellow-800">
            The PDF for this paper is not available under a CC 4.0 license. Please access it through the official publisher's website:
          </p>
          <a
            href={raw_metadata.doi_url}
            target="_blank"
            rel="noopener noreferrer"
            className="font-semibold text-slate-500 hover:underline break-all mt-2 inline-block"
          >
            {raw_metadata.doi_url}
          </a>
        </div>
        <div className="mt-8">
          <TabPanel tabs={tabsWithoutChat} activeTab={activeTab} setActiveTab={setActiveTab} />
          <div className="">
            {renderPanelContent()}
          </div>
        </div>
      </div>
    );

  }
}

export default PaperDetail;