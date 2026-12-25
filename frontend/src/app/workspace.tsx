import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

import { apiRequest, setActiveWorkspaceId } from '../features/organizations/api';
import { useAuth } from './auth-context';

export type WorkspaceRole = 'admin' | 'analyst' | 'reviewer';

export interface Workspace {
  id: string;
  name: string;
  slug: string | null;
  description: string | null;
  role: WorkspaceRole;
}

interface WorkspaceListResponse {
  items: Array<{
    id: string;
    name: string;
    slug: string | null;
    description: string | null;
    role: string;
  }>;
}

const STORAGE_KEY = 'verityra.workspace.id';

export function workspaceRoleLabel(role: WorkspaceRole): string {
  if (role === 'admin') return 'Admin';
  if (role === 'analyst') return 'Analyst';
  return 'Reviewer';
}

function asRole(value: string): WorkspaceRole {
  if (value === 'admin' || value === 'analyst' || value === 'reviewer') return value;
  return 'reviewer';
}

function readStoredWorkspaceId(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function membershipsFromUser(
  memberships: Array<{ workspace_id: string; workspace_name: string; role: string }>,
): Workspace[] {
  return memberships.map((membership) => ({
    id: membership.workspace_id,
    name: membership.workspace_name,
    slug: null,
    description: null,
    role: asRole(membership.role),
  }));
}

interface WorkspaceContextValue {
  workspace: Workspace | null;
  workspaces: Workspace[];
  loading: boolean;
  canWriteData: boolean;
  canReview: boolean;
  canManageMembers: boolean;
  setWorkspaceId: (workspaceId: string) => void;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [loadedForUserId, setLoadedForUserId] = useState<string | null>(null);
  const [loadedWorkspaces, setLoadedWorkspaces] = useState<Workspace[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(readStoredWorkspaceId);

  useEffect(() => {
    if (!user) {
      setLoadedForUserId(null);
      setLoadedWorkspaces([]);
      setSelectedId(null);
      return;
    }
    let active = true;
    (async () => {
      try {
        const response = await apiRequest<WorkspaceListResponse>('/workspaces');
        if (!active) return;
        setLoadedWorkspaces(
          response.items.map((item) => ({
            id: item.id,
            name: item.name,
            slug: item.slug,
            description: item.description,
            role: asRole(item.role),
          })),
        );
        setLoadedForUserId(user.id);
      } catch {
        // The auth payload already contains real memberships. Keep those if the
        // workspace list request fails, so the protected UI still has a UUID.
        if (!active) return;
        setLoadedWorkspaces(membershipsFromUser(user.memberships));
        setLoadedForUserId(user.id);
      }
    })();
    return () => {
      active = false;
    };
  }, [user]);

  const workspaces = useMemo<Workspace[]>(() => {
    if (!user) return [];
    if (loadedForUserId === user.id) return loadedWorkspaces;
    return membershipsFromUser(user.memberships);
  }, [loadedForUserId, loadedWorkspaces, user]);

  useEffect(() => {
    if (workspaces.length === 0) return;
    if (selectedId && workspaces.some((item) => item.id === selectedId)) return;
    const stored = readStoredWorkspaceId();
    const next = stored && workspaces.some((item) => item.id === stored) ? stored : workspaces[0].id;
    setSelectedId(next);
  }, [selectedId, workspaces]);

  const workspace = useMemo<Workspace | null>(() => {
    if (workspaces.length === 0) return null;
    return workspaces.find((item) => item.id === selectedId) ?? workspaces[0];
  }, [selectedId, workspaces]);

  const activeWorkspaceId = workspace?.id ?? null;
  // Set synchronously so child effects never request data with the previous workspace.
  setActiveWorkspaceId(activeWorkspaceId);

  useEffect(() => {
    if (!activeWorkspaceId) return;
    try {
      window.localStorage.setItem(STORAGE_KEY, activeWorkspaceId);
    } catch {
      // The selection still applies for this session when storage is blocked.
    }
  }, [activeWorkspaceId]);

  const setWorkspaceId = useCallback(
    (nextId: string) => {
      if (!workspaces.some((item) => item.id === nextId)) return;
      setActiveWorkspaceId(nextId);
      setSelectedId(nextId);
      try {
        window.localStorage.setItem(STORAGE_KEY, nextId);
      } catch {
        // The selection still applies for this session when storage is blocked.
      }
    },
    [workspaces],
  );

  const value = useMemo<WorkspaceContextValue>(() => {
    const role = workspace?.role;
    return {
      workspace,
      workspaces,
      loading: user !== null && loadedForUserId !== user.id && workspaces.length === 0,
      canWriteData: role === 'admin' || role === 'analyst',
      canReview: role === 'admin' || role === 'reviewer',
      canManageMembers: role === 'admin',
      setWorkspaceId,
    };
  }, [loadedForUserId, setWorkspaceId, user, workspace, workspaces]);

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace(): WorkspaceContextValue {
  const context = useContext(WorkspaceContext);
  if (!context) {
    throw new Error('useWorkspace must be used inside WorkspaceProvider.');
  }
  return context;
}
