import { Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { useI18n } from "@/i18n";
import type { Comment } from "@/lib/types";
import type { CommentsState } from "@/screens/module/comments/useComments";
import { Button } from "@/ui/Button";
import { ListRow } from "@/ui/ListRow";
import { Sheet } from "@/ui/Sheet";

function EditForm({ comment, state, onDone }: { comment: Comment; state: CommentsState; onDone: () => void }) {
  const { s } = useI18n();
  const [body, setBody] = useState(comment.body);
  const text = body.trim();
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (!text || state.save.isPending) return;
        if (text === comment.body) return onDone();
        state.save.mutate({ target: comment.id, body: text }, { onSuccess: onDone });
      }}
    >
      <textarea
        value={body}
        onChange={(event) => setBody(event.target.value)}
        maxLength={2000}
        rows={5}
        autoFocus
        className="block max-h-60 min-h-30 w-full resize-none rounded-md bg-surface px-3 py-3 text-input text-fg outline-none surface-ring placeholder:text-fg-3"
      />
      <Button type="submit" variant="primary" block className="mt-4" disabled={!text || state.save.isPending}>
        {s.common.save}
      </Button>
    </form>
  );
}

export function CommentSheets({ target, onClose, state }: { target: Comment | null; onClose: () => void; state: CommentsState }) {
  const { s } = useI18n();
  const [editing, setEditing] = useState<{ comment: Comment; open: boolean } | null>(null);
  const [shown, setShown] = useState<Comment | null>(null);
  if (target && target !== shown) setShown(target);
  const close = () => setEditing((value) => value && { ...value, open: false });

  return (
    <>
      <Sheet open={Boolean(target)} onClose={onClose}>
        <div className="grid grid-cols-1 gap-1">
          {shown?.mine && (
            <ListRow
              icon={Pencil}
              onClick={() => {
                onClose();
                setEditing({ comment: shown, open: true });
              }}
            >
              {s.common.edit}
            </ListRow>
          )}
          <ListRow
            icon={Trash2}
            danger
            onClick={() => {
              onClose();
              if (shown) state.remove(shown);
            }}
          >
            {s.common.remove}
          </ListRow>
        </div>
      </Sheet>
      <Sheet open={Boolean(editing?.open)} onClose={close} title={s.common.edit}>
        {editing && <EditForm key={editing.comment.id} comment={editing.comment} state={state} onDone={close} />}
      </Sheet>
    </>
  );
}
