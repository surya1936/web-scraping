"use client";

import { useEffect, useState } from "react";
import { getJobResult, JobResult, APIError } from "@/lib/api";

interface ScrapedData {
  title?: string;
  text?: string;
  images?: Array<{ url: string; alt: string }>;
  links?: Array<{ url: string; text: string }>;
  meta_tags?: Record<string, string>;
  scraped_at?: string;
}

interface ResultPreviewProps {
  jobId: string;
  failed: boolean;
}

export default function ResultPreview({ jobId, failed }: ResultPreviewProps) {
  const [result, setResult] = useState<JobResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showFullContent, setShowFullContent] = useState(false);

  useEffect(() => {
    const fetchResult = async () => {
      try {
        const data = await getJobResult(jobId);
        setResult(data);
      } catch (err) {
        if (err instanceof APIError) {
          setError(`Error: ${err.detail}`);
        } else {
          setError("Failed to fetch result");
        }
      } finally {
        setLoading(false);
      }
    };
    fetchResult();
  }, [jobId]);

  if (loading) {
    return (
      <div className="text-center py-8">
        <div className="inline-block w-8 h-8 border-4 border-blue-200 border-t-blue-600 rounded-full animate-spin mb-4" />
        <p className="text-gray-600">Loading result...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded-lg text-sm">
        {error}
      </div>
    );
  }

  if (!result) {
    return (
      <div className="bg-gray-50 border border-gray-200 rounded-lg p-6 text-center">
        <p className="text-gray-600">No result available</p>
      </div>
    );
  }

  if (failed || result.error) {
    return (
      <div className="bg-red-50 border-2 border-red-200 rounded-lg p-6">
        <h3 className="text-lg font-semibold text-red-900 mb-2">
          Scraping Failed
        </h3>
        <p className="text-red-800 mb-4">
          {result.error ?? "An unknown error occurred"}
        </p>
        <div className="text-sm text-red-700 bg-red-100 p-3 rounded">
          <p className="font-mono break-words">{result.url}</p>
        </div>
      </div>
    );
  }

  const data = result.scraped_data as ScrapedData | undefined;
  const text = data?.text ?? "";
  const images = data?.images ?? [];
  const links = data?.links ?? [];
  const metaTags = data?.meta_tags ?? {};
  const contentPreview = text.substring(0, 500);

  return (
    <div className="space-y-6">
      <div className="bg-green-50 border-2 border-green-200 rounded-lg p-4">
        <p className="text-green-800 font-semibold">Successfully scraped!</p>
      </div>

      <div className="space-y-3">
        <div>
          <p className="text-sm text-gray-500 mb-1">Website Title</p>
          <p className="text-lg font-semibold text-gray-900">
            {data?.title ?? "Untitled"}
          </p>
        </div>
        <div>
          <p className="text-sm text-gray-500 mb-1">URL</p>
          <p className="text-gray-900 break-all font-mono text-sm bg-gray-50 p-2 rounded">
            {result.url}
          </p>
        </div>
        {data?.scraped_at && (
          <div>
            <p className="text-sm text-gray-500 mb-1">Scraped At</p>
            <p className="text-gray-900">
              {new Date(data.scraped_at).toLocaleString()}
            </p>
          </div>
        )}
      </div>

      {text && (
        <div>
          <p className="text-sm text-gray-500 mb-2">Content Preview</p>
          <div className="bg-gray-50 border border-gray-200 rounded-lg p-4 max-h-48 overflow-y-auto">
            <p className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed">
              {showFullContent ? text : contentPreview}
              {text.length > 500 && !showFullContent && "..."}
            </p>
          </div>
          {text.length > 500 && (
            <button
              onClick={() => setShowFullContent(!showFullContent)}
              className="mt-2 text-sm text-blue-600 hover:text-blue-700 font-medium"
            >
              {showFullContent ? "Show less" : "Show more"}
            </button>
          )}
        </div>
      )}

      <div className="grid grid-cols-3 gap-4 text-center">
        <div className="bg-blue-50 rounded-lg p-3">
          <p className="text-2xl font-bold text-blue-600">{images.length}</p>
          <p className="text-sm text-blue-700">Images</p>
        </div>
        <div className="bg-purple-50 rounded-lg p-3">
          <p className="text-2xl font-bold text-purple-600">{links.length}</p>
          <p className="text-sm text-purple-700">Links</p>
        </div>
        <div className="bg-green-50 rounded-lg p-3">
          <p className="text-2xl font-bold text-green-600">
            {Object.keys(metaTags).length}
          </p>
          <p className="text-sm text-green-700">Meta Tags</p>
        </div>
      </div>

{result.download_url && (
  <a
    href={result.download_url}
    download={`scrape-${jobId}.md`}
    className="block w-full bg-green-600 hover:bg-green-700 text-white font-semibold py-3 px-4 rounded-lg text-center transition-colors"
  >
    Download Markdown File
  </a>
)}
    </div>
  );
}
