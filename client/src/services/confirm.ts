import { ref } from 'vue'

export interface ConfirmRequest {
  title: string
  body?: string
  confirmLabel?: string
}

interface PendingConfirm extends ConfirmRequest {
  resolve: (confirmed: boolean) => void
}

/** The one confirmation on screen; ConfirmHost (mounted in AppLayout) renders it. */
export const pendingConfirm = ref<PendingConfirm | null>(null)

/** Styled replacement for window.confirm: resolves true only when the user presses the confirm button. */
export function confirmAction(request: ConfirmRequest): Promise<boolean> {
  pendingConfirm.value?.resolve(false)
  return new Promise((resolve) => {
    pendingConfirm.value = { ...request, resolve }
  })
}

export function settleConfirm(confirmed: boolean) {
  const current = pendingConfirm.value
  pendingConfirm.value = null
  current?.resolve(confirmed)
}
