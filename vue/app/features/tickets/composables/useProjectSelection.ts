import { onBeforeUnmount, onMounted, ref, watch } from 'vue';

import { useAuthStore } from '~/features/auth/store/useAuthStore';
import { isAbortError } from '~/shared/api/isAbortError';

import { useProjectApi } from '../api/projectApi';
import type { Project } from '../types/project';
import { ALL_PROJECTS } from '../utils/filterTickets';
import { resolveInitialProjectId } from '../utils/resolveProjectSelection';

const PROJECT_ERROR = 'プロジェクトを取得できませんでした。';

/**
 * プロジェクト一覧の取得と、選択中のプロジェクトを URL（?project=）と同期する。
 * - 最初の一覧が届いたときだけ、URL（またはデモモードの先頭）から選択を復元する。
 * - 選択中のプロジェクトが一覧から消えたら、全体表示へ戻す。
 * - 新しい取得を始めたら前の取得を中断し、遅れて届いた古い応答は使わない。
 */
export function useProjectSelection() {
  const api = useProjectApi();
  const auth = useAuthStore();
  const route = useRoute();
  const router = useRouter();
  const demoMode = useRuntimeConfig().public.demoMode === true;

  const projects = ref<Project[]>([]);
  const selectedProjectId = ref(ALL_PROJECTS);
  const loading = ref(true);
  const error = ref<string | null>(null);

  let restored = false;
  let controller: AbortController | null = null;
  let sequence = 0;

  const writeQuery = (projectId: string) => {
    const query = { ...route.query };

    if (projectId === ALL_PROJECTS) {
      delete query.project;
    } else {
      query.project = projectId;
    }

    return router.replace({ query });
  };

  async function select(projectId: string): Promise<void> {
    selectedProjectId.value = projectId;
    await writeQuery(projectId);
  }

  async function load(): Promise<void> {
    if (!auth.isAuthenticated) {
      return;
    }

    controller?.abort();
    const current = new AbortController();
    controller = current;
    const mine = ++sequence;
    loading.value = true;

    try {
      const items = await api.fetchProjects({}, current.signal);

      if (mine !== sequence) {
        return;
      }

      projects.value = items;
      error.value = null;

      if (!restored) {
        restored = true;
        const requested = route.query.project;
        await select(
          resolveInitialProjectId(
            items,
            typeof requested === 'string' ? requested : null,
            demoMode,
          ),
        );
      } else if (
        selectedProjectId.value !== ALL_PROJECTS &&
        !items.some((project) => project.id === selectedProjectId.value)
      ) {
        await select(ALL_PROJECTS);
      }
    } catch (failure) {
      if (mine === sequence && !isAbortError(failure)) {
        error.value =
          failure instanceof Error ? failure.message : PROJECT_ERROR;
      }
    } finally {
      if (mine === sequence) {
        loading.value = false;
      }
    }
  }

  /**
   * 表示は変えず、各プロジェクトのボード版番号だけ最新にする（チケットの書き込み後に使う）。
   * 取得中に一覧の読み込みが始まったら、その結果を優先して古い応答は捨てる。
   */
  async function refreshBoardVersions(): Promise<void> {
    if (!auth.isAuthenticated) {
      return;
    }

    const started = sequence;
    try {
      const items = await api.fetchProjects({});

      if (started === sequence) {
        projects.value = items;
      }
    } catch {
      // 版番号が古いままでも、移動は 409 になり再読み込みで直る
    }
  }

  /** 移動の成功で返った新しいボード版番号を、そのプロジェクトへ反映する */
  function setBoardVersion(projectId: string, version: number): void {
    projects.value = projects.value.map((project) =>
      project.id === projectId
        ? { ...project, boardVersion: version }
        : project,
    );
  }

  onMounted(load);
  onBeforeUnmount(() => {
    controller?.abort();
    sequence += 1;
  });
  watch(
    () => auth.sessionRevision,
    () => {
      void load();
    },
  );

  return {
    projects,
    selectedProjectId,
    loading,
    error,
    select,
    retry: load,
    refreshBoardVersions,
    setBoardVersion,
  };
}
