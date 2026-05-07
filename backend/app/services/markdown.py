import logging
from typing import Dict, Any
from pathlib import Path
from app.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


class MarkdownService:
    def __init__(self, output_dir: str = settings.OUTPUT_DIR):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save_scraped_data(self, job_id: str, data: Dict[str, Any]) -> str:
        markdown_content = self._build_markdown(data)
        file_path = self.output_dir / f"{job_id}.md"

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(markdown_content)
            logger.info(f"Saved markdown to {file_path}")
            return str(file_path)
        except Exception as e:
            logger.error(f"Failed to save markdown for job {job_id}: {str(e)}")
            raise

    def get_file_path(self, job_id: str) -> Path:
        return self.output_dir / f"{job_id}.md"

    def file_exists(self, job_id: str) -> bool:
        return self.get_file_path(job_id).exists()

    def _build_markdown(self, data: Dict[str, Any]) -> str:
        lines = []

        # Title
        title = data.get("title", "Untitled")
        lines.append(f"# {title}\n")

        # Metadata
        lines.append("## Metadata\n")
        url = data.get("url", "")
        scraped_at = data.get("scraped_at", "Unknown")
        if url:
            lines.append(f"- **URL:** {url}")
        lines.append(f"- **Scraped at:** {scraped_at}\n")

        # Meta tags
        meta_tags = data.get("meta_tags", {})
        if meta_tags:
            lines.append("\n### Meta Tags\n")
            for key, value in meta_tags.items():
                lines.append(f"- **{key}:** {value}")
            lines.append("")

        # Text content
        text = data.get("text", "")
        if text:
            lines.append("\n## Content\n")
            lines.append(text)
            lines.append("")

        # Images
        images = data.get("images", [])
        if images:
            lines.append("\n## Images\n")
            for img in images:
                img_url = img.get("url", "")
                alt = img.get("alt", "Image") or "Image"
                lines.append(f"- ![{alt}]({img_url})")
            lines.append("")

        # Links
        links = data.get("links", [])
        if links:
            lines.append("\n## Links\n")
            for link in links:
                link_url = link.get("url", "")
                link_text = link.get("text", "Link") or "Link"
                lines.append(f"- [{link_text}]({link_url})")
            lines.append("")

        return "\n".join(lines)