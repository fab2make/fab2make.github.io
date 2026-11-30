// src/components/PaperCard.jsx

import React from 'react';
import { Link } from 'react-router-dom';
import ImageGallery from './ImageGallery';
import AccordionGroup from './AccordionGroup';
import { useAuth } from '../context/AuthContext'; // 导入useAuth
import useImageAspectRatio from '../hooks/useImageAspectRatio';
import { DocumentTextIcon, UsersIcon, GlobeAltIcon, LinkIcon, VideoCameraIcon, CpuChipIcon, CodeBracketSquareIcon, CalendarDaysIcon } from '@heroicons/react/24/outline';

// --- ↓↓↓ 布局A: 双栏布局 (用于普通/竖向图片) ↓↓↓ ---
const TwoColumnLayout = ({ paperData, image }) => {
  // 从传入的 paperData 中解构所需信息
  const { paper, metadata, authorString, conferenceInfo, hyperlinks, fabricationTags, domainTags, oneSentenceOverview, pitch } = paperData;
  const { user, toggleSavePaper } = useAuth();
  const isSaved = user?.profile?.saved_papers?.includes(paper.id);

  return (
    <div className="grid grid-cols-12 gap-x-8 mb-4">
      {/* --- 左侧：封面图 --- */}
      <div className="col-span-12 md:col-span-6">
        {image ? (
          <Link to={`/papers/${paper.id}`} className="block group">
            <figure>
              {/* --- ↓↓↓ 关键修正区域 ↓↓↓ --- */}
              {/* 1. 使用一个flex容器来居中图片，并设置一个背景色 */}
              <div className="w-full flex justify-center bg-white rounded-md">
                <img
                  src={image.url}
                  alt={image.summary || 'Cover image'}
                  // 2. 设置最大高度，并让宽度自适应，object-contain防止图片变形
                  className="max-h-80 w-auto rounded-md object-contain group-hover:opacity-90 transition-opacity mb-2"
                />
              </div>
              {/* --- ↑↑↑ 修正结束 ↑↑↑ --- */}
              <figcaption className="text-xs text-gray-500 mt-2 text-center" title={image.summary}>
                {image.summary}
              </figcaption>
            </figure>
          </Link>
        ) : (
          <div className="aspect-w-4 aspect-h-3 bg-gray-100 rounded-md flex items-center justify-center">
            <span className="text-sm text-gray-400">No Teaser Image</span>
          </div>
        )}
      </div>

      {/* --- 右侧：元数据 (保持不变) --- */}
      <div className="col-span-12 md:col-span-6 flex flex-col mt-4 md:mt-0">
        <div className="flex justify-between items-start mb-4">
          <div className='flex flex-col flex-grow mr-4'>
            <Link to={`/papers/${paper.id}`} className="block">
              <h2 className="text-xl md:text-xl font-semibold text-slate-700 hover:underline">{oneSentenceOverview}</h2>
            </Link>
          </div>
          <button
            onClick={(e) => { e.preventDefault(); e.stopPropagation(); if (!user) { alert('Please log in to save papers.'); return; } toggleSavePaper(paper.id); }}
            title={isSaved ? "Remove from collections" : "Save to collections"}
            className="relative z-20 flex-shrink-0 flex items-center text-sm font-medium text-gray-500 hover:text-gray-900 transition-colors border-slate-200 border p-2 rounded-md hover:bg-gray-100 focus:outline-none"
          >
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" className={`w-5 h-5 inline-block mr-1.5 transition-colors ${isSaved ? 'text-yellow-500 fill-current' : 'fill-none stroke-current'}`}>
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z" />
            </svg>
            {isSaved ? 'Saved' : 'Save'}
          </button>
        </div>

        <p className='text-slate-600 text-sm mb-4'>{pitch}</p>

        <div className="flex flex-wrap gap-2">
          {fabricationTags.map((tag) => <span key={tag} className="px-2 py-1 bg-violet-100 text-slate-700 text-xs font-medium rounded-full">{tag}</span>)}
          {domainTags.map((tag) => <span key={tag} className="px-2 py-1 bg-orange-100 text-slate-700 text-xs font-medium rounded-full">{tag}</span>)}
        </div>

        {hyperlinks.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-3">
            {hyperlinks.map((link, index) => (
              <a key={index} href={link.url} target="_blank" rel="noopener noreferrer" className="flex-shrink-0 inline-flex items-center gap-x-2 px-3 py-1.5 bg-white text-slate-700 text-xs font-semibold rounded-md border border-slate-200 hover:bg-slate-100 hover:border-slate-300 transition-all duration-200" onClick={(e) => e.stopPropagation()}>
                <link.icon className="h-4 w-4 text-slate-500" />
                {link.label}
              </a>
            ))}
          </div>
        )}

        <div className="flex-grow"></div>

        <div className="w-full border-t border-slate-100 mt-4 pt-4">
          <div className="flex items-start text-sm mt-2">
            <CalendarDaysIcon className="h-5 w-5 text-gray-500 mr-3 flex-shrink-0" />
            <p className="text-gray-500 text-sm">{paperData.formattedDate}</p>
          </div>
          <div className="flex items-start text-sm mt-2">
            <DocumentTextIcon className="h-5 w-5 text-gray-500 mr-3 flex-shrink-0" />
            <div>
              <h3 className="text-gray-500 text-sm inline">{metadata.title}</h3>
              <span className="text-gray-500 text-sm ml-2">{conferenceInfo}</span>
            </div>
          </div>
          <div className="flex items-start text-base mt-2">
            <UsersIcon className="h-5 w-5 text-gray-500 mr-3 flex-shrink-0" />
            <p className="text-gray-500 text-sm">{authorString}</p>
          </div>
        </div>
      </div>
    </div>
  );
};


// --- ↓↓↓ 布局B: 单栏布局 (用于超宽图片) ↓↓↓ ---
// --- 布局B: 单栏布局 (用于超宽图片) ---
const SingleColumnLayout = ({ paperData, image }) => {
  // 从传入的 paperData 中解构所需信息
  const { paper, metadata, authorString, conferenceInfo, hyperlinks, fabricationTags, domainTags, oneSentenceOverview, pitch } = paperData;
  const { user, toggleSavePaper } = useAuth();
  const isSaved = user?.profile?.saved_papers?.includes(paper.id);

  return (
    <>
      <div className="flex justify-between items-start mb-4">
        <div className='flex flex-col flex-grow mr-4'>
          <Link to={`/papers/${paper.id}`} className="block" target="_blank" rel="noopener noreferrer">
            <h2 className="text-xl md:text-xl font-semibold text-slate-700 mb-4 hover:underline">{oneSentenceOverview}</h2>
          </Link>
          <p className='text-slate-600 text-sm'>{pitch}</p>
        </div>
        <button
          onClick={(e) => { e.preventDefault(); e.stopPropagation(); if (!user) { alert('Please log in to save papers.'); return; } toggleSavePaper(paper.id); }}
          title={isSaved ? "Remove from collections" : "Save to collections"}
          className="relative z-20 flex-shrink-0 flex items-center text-sm font-medium text-gray-500 hover:text-gray-900 transition-colors border-slate-200 border p-2 rounded-md hover:bg-gray-100 focus:outline-none"
        >
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" className={`w-5 h-5 inline-block mr-1.5 transition-colors ${isSaved ? 'text-yellow-500 fill-current' : 'fill-none stroke-current'}`}>
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z" />
          </svg>
          {isSaved ? 'Saved' : 'Save'}
        </button>
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        {fabricationTags.map((tag) => <span key={tag} className="px-2 py-1 bg-violet-100 text-slate-700 text-xs font-medium rounded-full">{tag}</span>)}
        {domainTags.map((tag) => <span key={tag} className="px-2 py-1 bg-orange-100 text-slate-700 text-xs font-medium rounded-full">{tag}</span>)}
      </div>

      {hyperlinks.length > 0 && (
        <div className="mt-4 border-slate-100 flex flex-wrap gap-3 mb-4">
          {hyperlinks.map((link, index) => (
            <a key={index} href={link.url} target="_blank" rel="noopener noreferrer" className="flex-shrink-0 inline-flex items-center gap-x-2 px-3 py-1.5 bg-white text-slate-700 text-xs font-semibold rounded-md border border-slate-200 hover:bg-slate-100 hover:border-slate-300 transition-all duration-200" onClick={(e) => e.stopPropagation()}>
              <link.icon className="h-4 w-4 text-slate-500" />
              {link.label}
            </a>
          ))}
        </div>
      )}

      <div className="w-full border-t border-slate-100 mt-4"></div>

      <div className="mt-4 mb-4">
        <div className="flex items-start text-sm mt-2">
          <CalendarDaysIcon className="h-5 w-5 text-gray-500 mr-3 flex-shrink-0" />
          <p className="text-gray-500 text-sm">{paperData.formattedDate}</p>
        </div>
        <div className="flex items-start text-sm mt-2">
          <DocumentTextIcon className="h-5 w-5 text-gray-500 mr-3 flex-shrink-0" />
          <div>
            <h3 className="text-gray-500 text-sm inline">{metadata.title}</h3>
            <span className="text-gray-500 text-sm ml-2">{conferenceInfo}</span>
          </div>
        </div>
        <div className="flex items-start text-base mt-2">
          <UsersIcon className="h-5 w-5 text-gray-500 mr-3 flex-shrink-0" />
          <p className="text-gray-500 text-sm">{authorString}</p>
        </div>
      </div>

      {/* --- ↓↓↓ 关键修正区域 ↓↓↓ --- */}
      <div className="mt-4 mb-4">
        {image ? (
          <Link to={`/papers/${paper.id}`} className="block group">
            <figure>
              {/* 1. 使用一个flex容器来居中图片 */}
              <div className="w-full flex justify-center bg-white rounded-md">
                <img
                  src={image.url}
                  alt={image.summary || 'Cover image'}
                  // 2. 设置最大高度，并让宽度自适应
                  className="max-h-60 w-auto rounded-md object-contain group-hover:opacity-90 transition-opacity"
                />
              </div>
              <figcaption className="text-xs text-gray-500 mt-2 text-center" title={image.summary}>
                {image.summary}
              </figcaption>
            </figure>
          </Link>
        ) : (
          // 如果没有图片，则不显示任何内容
          null
        )}
      </div>
      {/* --- ↑↑↑ 修正结束 ↑↑↑ --- */}
    </>
  );
};

const PaperCard = ({ paper }) => {
  // --- 数据提取 ---
  const metadata = paper.raw_metadata || {};
  const coverImage = (paper.teaser_image && paper.teaser_image.length > 0) ? paper.teaser_image[0] : null;

  // --- 使用自定义Hook来动态获取宽高比 ---
  const { aspectRatio, isLoading: isAspectRatioLoading } = useImageAspectRatio(coverImage?.url);

  // --- 根据宽高比决定布局类型 ---
  let layoutType = 'twoColumn'; // 默认双栏
  if (!isAspectRatioLoading && aspectRatio) {
    if (aspectRatio > 3) {
      layoutType = 'singleColumn'; // 如果图片非常宽 (宽高比 > 4)，则切换为单栏布局
    }
  }


  // --- 其他数据格式化 ---
  const oneSentenceOverview = metadata.Description?.version1_title || 'A brief overview of the paper.';
  const pitch = metadata.Description?.version2_pitch || '';
  const authors = metadata.author_details || [];
  const publicationDate = metadata.publication_date;
  const conferenceAcronym = metadata.conference_acronym || '';
  const fabricationTags = metadata.Fabrication_Method_Tags || [];
  const domainTags = metadata.Domain_Tags || [];

  const hyperlinks = [];
  if (metadata.Documentation_URL && metadata.Documentation_URL !== 'N/A') {
    hyperlinks.push({ label: 'Documentation', url: metadata.Documentation_URL, icon: LinkIcon });
  }
  if (metadata.Hardware_Tags?.custom_hardware_url && metadata.Hardware_Tags.custom_hardware_url !== 'N/A') {
    hyperlinks.push({ label: 'Custom Hardware', url: metadata.Hardware_Tags.custom_hardware_url, icon: CpuChipIcon });
  }
  if (metadata.Software_Tags?.custom_software_url && metadata.Software_Tags.custom_software_url !== 'N/A') {
    hyperlinks.push({ label: 'Custom Software', url: metadata.Software_Tags.custom_software_url, icon: CodeBracketSquareIcon });
  }
  if (metadata.video_link && metadata.video_link.length > 0) {
    metadata.video_link.forEach((videoUrl, index) => {
      hyperlinks.push({ label: `Video ${index + 1}`, url: videoUrl, icon: VideoCameraIcon });
    });
  }
  if (metadata.doi_url && metadata.doi_url !== 'N/A') {
    hyperlinks.push({ label: 'Publisher Site', url: metadata.doi_url, icon: GlobeAltIcon });
  }

  const authorString = authors.length > 0
    ? authors.map(author => `${author.given_names} ${author.surname}`).join(', ')
    : 'Unknown Authors';

  const conferenceInfo = publicationDate ? `(${conferenceAcronym})` : '';
  const formattedDate = publicationDate
    ? new Date(publicationDate).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    })
    : null;

  // 将所有需要传递的数据打包到一个对象中，方便传递
  const paperData = { paper, metadata, authorString, conferenceInfo, hyperlinks, fabricationTags, domainTags, oneSentenceOverview, pitch, formattedDate };

  // 骨架屏，用于在计算宽高比时显示
  const SkeletonLoader = () => (
    <div className="animate-pulse">
      <div className="grid grid-cols-12 gap-x-8 mb-4">
        <div className="col-span-12 md:col-span-6"><div className="aspect-w-4 aspect-h-3 bg-slate-200 rounded-md"></div></div>
        <div className="col-span-12 md:col-span-6 flex flex-col mt-4 md:mt-0">
          <div className="h-6 bg-slate-200 rounded w-3/4 mb-4"></div>
          <div className="h-4 bg-slate-200 rounded w-full mb-2"></div>
          <div className="h-4 bg-slate-200 rounded w-5/6"></div>
          <div className="flex-grow"></div>
          <div className="h-10 bg-slate-200 rounded w-full mt-4"></div>
        </div>
      </div>
    </div>
  );

  return (
    <div className="py-6 md:py-8 border-slate-300 border bg-white rounded-md shadow-sm">
      <div className="px-6 md:px-8">
        {isAspectRatioLoading ? (
          <SkeletonLoader />
        ) : layoutType === 'twoColumn' ? (
          // 双栏布局：图片画廊在外部渲染
          <>
            {/* <TwoColumnLayout paperData={paperData} image={coverImage} /> */}
            <SingleColumnLayout paperData={paperData} image={coverImage} />

            <ImageGallery images={paper.image_gallery || []} />
          </>
        ) : (
          // 单栏布局：图片画廊在内部渲染
          <>
            <SingleColumnLayout paperData={paperData} image={coverImage} />
            <ImageGallery images={paper.image_gallery || []} />
          </>

        )}
      </div>

      {/* Accordion Group 始终在最下方 */}
      <div>
        <div className="mt-6 flex border-y border-slate-300">
          <div className="w-6 md:w-8 flex-shrink-0 bg-[repeating-linear-gradient(135deg,rgba(226,232,240,1)_0,rgba(226,232,240,1)_1px,transparent_1px,transparent_10px)] border-r border-slate-300"></div>
          <div className="flex-grow" onClick={(e) => { e.preventDefault(); e.stopPropagation(); }}>
            <AccordionGroup rawMetadata={metadata} />
          </div>
          <div className="w-6 md:w-8 flex-shrink-0 bg-[repeating-linear-gradient(45deg,rgba(226,232,240,1)_0,rgba(226,232,240,1)_1px,transparent_1px,transparent_10px)] border-l border-slate-300"></div>
        </div>
      </div>
    </div>
  );
};

export default PaperCard;