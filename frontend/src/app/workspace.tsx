import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

export interface DemoWorkspace {
  id: string;
  name: string;
  shortName: string;
  initial: string;
  note: string;
}

export const DEMO_WORKSPACES: DemoWorkspace[] = [
  {
    id: 'verityra-research',
    name: 'Verityra Research',
    shortName: 'Research',
    initial: 'V',
    note: 'Demo workspace',
  },
  {
    id: 'procurement-watch',
    name: 'Public Procurement Watch',
    shortName: 'Procurement',
    initial: 'P',
    note: 'Demo workspace',
  },
];

const STORAGE_KEY = 'verityra.demo.workspace';

interface WorkspaceContextValue {
  workspace: DemoWorkspace;
  workspaces: DemoWorkspace[];
  setWorkspaceId: (workspaceId: string) => void;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

function readStoredWorkspaceId(): string {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored && DEMO_WORKSPACES.some((item) => item.id === stored)) {
      return stored;
    }
  } catch {
    // Storage can be blocked. Fall back to the first demo workspace.
  }
  return DEMO_WORKSPACES[0].id;
}

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [workspaceId, setWorkspaceIdState] = useState<string>(readStoredWorkspaceId);

  const setWorkspaceId = useCallback((nextId: string) => {
    if (!DEMO_WORKSPACES.some((item) => item.id === nextId)) return;
    setWorkspaceIdState(nextId);
    try {
      window.localStorage.setItem(STORAGE_KEY, nextId);
    } catch {
      // The selection still applies for this session when storage is blocked.
    }
  }, []);

  const value = useMemo<WorkspaceContextValue>(() => {
    const workspace =
      DEMO_WORKSPACES.find((item) => item.id === workspaceId) ?? DEMO_WORKSPACES[0];
    return { workspace, workspaces: DEMO_WORKSPACES, setWorkspaceId };
  }, [setWorkspaceId, workspaceId]);

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace(): WorkspaceContextValue {
  const context = useContext(WorkspaceContext);
  if (!context) {
    throw new Error('useWorkspace must be used inside WorkspaceProvider.');
  }
  return context;
}
