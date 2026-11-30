// src/components/AccordionGroup.jsx

import React, { useState } from 'react';
import AccordionButton from './AccordionButton';

// 一个辅助组件，用于渲染带标题的标签列表
const TagSection = ({ title, tags }) => {
  if (!tags || tags.length === 0) return null;
  return (
    <div>
      <h4 className="font-semibold text-gray-700 mt-4 mb-2">{title}</h4>
      <div className="flex flex-wrap gap-2">
        {tags.map((tag, index) => (
          <span key={index} className="px-2 py-1 bg-gray-100 text-gray-800 text-xs rounded">
            {tag}
          </span>
        ))}
      </div>
    </div>
  );
};


const AccordionGroup = ({ rawMetadata }) => {
  const [activeTab, setActiveTab] = useState(null);

  if (!rawMetadata) return null; // 如果没有元数据，则不渲染任何内容

  const tabs = ['Summary', 'Application', 'Requirement', 'Takeaway'];
  const details = rawMetadata.Description?.version3_details || {};

  const handleTabClick = (title) => {
    setActiveTab(prev => (prev === title ? null : title));
  };

  const renderContent = () => {
    switch (activeTab) {
      case 'Summary':
        return (
          <div className="space-y-4">
            <div>
              <h3 className="font-bold text-gray-800">What's the Problem / Opportunity?</h3>
              <p className="mt-1">{details.problem_opportunity}</p>
            </div>
            {details.fab_summary && (
              <div>
                <h3 className="font-bold text-gray-800 mt-4">What does the Research do?</h3>
                <p className="mt-1">{details.fab_summary.what}</p>
                <h3 className="font-bold text-gray-800 mt-4">Fabrication Steps</h3>
                <ol className="list-decimal list-inside mt-2 space-y-1">
                  {details.fab_summary.steps?.map((step, i) => <li key={i}>{step}</li>)}
                </ol>
              </div>
            )}
            {details.performance_highlights && (
              <div>
                <h3 className="font-bold text-gray-800 mt-4">Performance Highlights</h3>
                <ul className="list-disc list-inside mt-2 space-y-1">
                  {details.performance_highlights.map((highlight, i) => <li key={i}>{highlight}</li>)}
                </ul>
              </div>
            )}
          </div>
        );
      case 'Application':
        return (
          <div className="space-y-4">
            {details.application_space?.map((app, index) => (
              <div key={index} className="p-3 bg-slate-50 rounded">
                <h4 className="font-semibold text-gray-800">{app.tag}</h4>
                <p className="mt-1">{app.description}</p>
              </div>
            ))}
          </div>
        );
      case 'Requirement':
        return (
          <div>
            <TagSection title="Fabrication Methods" tags={rawMetadata.Fabrication_Method_Tags} />
            <TagSection title="Materials" tags={rawMetadata.Material_Tags} />
            <TagSection title="Components" tags={rawMetadata.Component_Tags} />
            <TagSection title="Off-the-shelf Hardware" tags={rawMetadata.Hardware_Tags?.off_the_shelf_hardware} />
            <TagSection title="Off-the-shelf Software" tags={rawMetadata.Software_Tags?.off_the_shelf_software} />

            {rawMetadata.Required_Skills && (
              <div>
                <h4 className="font-semibold text-gray-700 mt-4 mb-2">Required Skills</h4>
                <ul className="list-disc list-inside mt-2 space-y-2">
                  {rawMetadata.Required_Skills.map((skill, i) => (
                    <li key={i}><span className="font-semibold">{skill.skill} (Level {skill.level}):</span> {skill.rationale}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        );
      case 'Takeaway':
        return (
          <div className="space-y-6">
            <div>
              <h3 className="font-bold text-gray-800">Reusable Techniques</h3>
              <ul className="list-disc list-inside mt-2 space-y-2">
                {rawMetadata.Reusable_Techniques?.map((tech, i) => (
                  <li key={i}>
                    <span className="font-semibold">{tech.goal}:</span> {tech.technique}
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h3 className="font-bold text-gray-800">Inspirational Takeaways</h3>
              <ul className="list-disc list-inside mt-2 space-y-1">
                {rawMetadata.Inspirational_Takeaways?.map((takeaway, i) => <li key={i}>{takeaway}</li>)}
              </ul>
            </div>
          </div>
        );
      default:
        return null;
    }
  };

  return (
    <div className="w-full">
      <div className="grid grid-cols-4 divide-x divide-slate-300">
        {tabs.map((tabTitle) => (
          <AccordionButton
            key={tabTitle}
            title={tabTitle}
            isActive={activeTab === tabTitle}
            onClick={() => handleTabClick(tabTitle)}
          />
        ))}
      </div>

      {activeTab && (
        <div className="p-6 text-gray-700 text-sm border-t border-slate-300 bg-white">
          {renderContent()}
        </div>
      )}
    </div>
  );
};

export default AccordionGroup;