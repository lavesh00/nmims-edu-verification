import { useCallback, useEffect, useRef, useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

/**
 * In-portal document preview.
 *
 * The file is fetched as a Blob and rendered from an object URL rather than
 * being navigated to. That keeps the server free to send every stored file as
 * `Content-Disposition: attachment` with a server-derived content type, so no
 * uploaded file is ever served as a top-level document the browser would
 * execute — while the reviewer still sees it without leaving the portal.
 *
 * Only PDFs and images are rendered. Anything else (a .doc/.docx, or a legacy
 * upload whose type the server declined to identify) falls back to a download,
 * which is the only safe way to hand those over.
 */

export interface DocumentViewerProps {
  open: boolean;
  onClose: () => void;
  /** Loads the file. Re-created per open; kept in a ref so it never re-fetches on re-render. */
  load: () => Promise<Blob>;
  /** Shown in the dialog header. */
  title: string;
  /** Used when the viewer falls back to, or the user asks for, a download. */
  filename?: string;
}

type State =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; url: string; type: string };

const isPdf = (type: string) => type === "application/pdf";
const isImage = (type: string) => type.startsWith("image/");

export default function DocumentViewer({ open, onClose, load, title, filename }: DocumentViewerProps) {
  const [state, setState] = useState<State>({ status: "loading" });
  const urlRef = useRef<string | null>(null);
  const loadRef = useRef(load);
  loadRef.current = load;

  const revoke = useCallback(() => {
    if (urlRef.current) {
      URL.revokeObjectURL(urlRef.current);
      urlRef.current = null;
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setState({ status: "loading" });

    loadRef
      .current()
      .then((blob) => {
        if (cancelled) return;
        const url = URL.createObjectURL(blob);
        urlRef.current = url;
        setState({ status: "ready", url, type: blob.type || "application/octet-stream" });
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const message = err instanceof Error ? err.message : "Could not open this document";
        setState({ status: "error", message });
      });

    return () => {
      cancelled = true;
      revoke();
    };
  }, [open, revoke]);

  const download = () => {
    if (state.status !== "ready") return;
    const link = document.createElement("a");
    link.href = state.url;
    link.download = filename || "document";
    link.click();
  };

  const openInNewTab = () => {
    if (state.status !== "ready") return;
    window.open(state.url, "_blank", "noopener,noreferrer");
  };

  const previewable = state.status === "ready" && (isPdf(state.type) || isImage(state.type));

  return (
    <Dialog open={open} onOpenChange={(next) => { if (!next) onClose(); }}>
      <DialogContent className="max-w-5xl w-[95vw] p-0 gap-0">
        <DialogHeader className="px-6 pt-5 pb-3 border-b">
          <DialogTitle className="pr-8 text-base font-semibold break-words">{title}</DialogTitle>
        </DialogHeader>

        <div className="flex items-center gap-2 px-6 py-3 border-b bg-muted/40">
          <button
            type="button"
            onClick={download}
            disabled={state.status !== "ready"}
            className="btn-secondary btn-sm disabled:opacity-50"
          >
            Download
          </button>
          {previewable && (
            <button type="button" onClick={openInNewTab} className="btn-secondary btn-sm">
              Open in new tab
            </button>
          )}
          {state.status === "ready" && (
            <span className="ml-auto text-xs text-muted-foreground">{state.type}</span>
          )}
        </div>

        <div className="bg-muted/20" style={{ height: "min(72vh, 800px)" }}>
          {state.status === "loading" && (
            <div className="h-full flex items-center justify-center text-sm text-muted-foreground">
              Loading document…
            </div>
          )}

          {state.status === "error" && (
            <div className="h-full flex flex-col items-center justify-center gap-2 px-6 text-center">
              <p className="text-sm font-medium text-destructive">{state.message}</p>
              <p className="text-xs text-muted-foreground">
                If this keeps happening, the document may no longer be available. Contact the
                Examination Department.
              </p>
            </div>
          )}

          {state.status === "ready" && isPdf(state.type) && (
            <iframe
              src={state.url}
              title={title}
              className="w-full h-full border-0"
            />
          )}

          {state.status === "ready" && isImage(state.type) && (
            <div className="h-full overflow-auto flex items-start justify-center p-4">
              <img src={state.url} alt={title} className="max-w-full h-auto" />
            </div>
          )}

          {state.status === "ready" && !previewable && (
            <div className="h-full flex flex-col items-center justify-center gap-3 px-6 text-center">
              <p className="text-sm font-medium">This file type can't be previewed in the browser.</p>
              <p className="text-xs text-muted-foreground max-w-sm">
                Word documents and unrecognised files open in their own application. Download it to
                view.
              </p>
              <button type="button" onClick={download} className="btn-primary btn-sm">
                Download {filename ? `“${filename}”` : "file"}
              </button>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
