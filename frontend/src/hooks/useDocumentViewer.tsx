import { useCallback, useState } from "react";
import DocumentViewer from "@/components/DocumentViewer";

interface Doc {
  load: () => Promise<Blob>;
  title: string;
  filename?: string;
}

/**
 * Drives a single DocumentViewer per page.
 *
 * Usage:
 *   const { viewDocument, viewerElement } = useDocumentViewer();
 *   <button onClick={() => viewDocument({ title, filename, load })}>View</button>
 *   {viewerElement}
 */
export function useDocumentViewer() {
  const [doc, setDoc] = useState<Doc | null>(null);

  const viewDocument = useCallback((next: Doc) => setDoc(next), []);
  const closeViewer = useCallback(() => setDoc(null), []);

  const viewerElement = doc ? (
    <DocumentViewer
      open
      onClose={closeViewer}
      load={doc.load}
      title={doc.title}
      filename={doc.filename}
    />
  ) : null;

  return { viewDocument, closeViewer, viewerElement };
}

export default useDocumentViewer;
