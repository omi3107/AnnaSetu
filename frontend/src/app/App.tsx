import { createBrowserRouter, RouterProvider } from 'react-router';
import { AuthProvider, createAuthStore, createCognitoAuth } from '../features/accounts-roles';
import { Splash } from '../features/landing';
import '../i18n';
import { api } from '../lib/api';
import { routes } from './routes';

const router = createBrowserRouter(routes);
const cognito = createCognitoAuth({
  region: import.meta.env.VITE_COGNITO_REGION ?? 'ap-south-1',
  clientId: import.meta.env.VITE_COGNITO_CLIENT_ID ?? '',
});
const authStore = createAuthStore(cognito);

export function App() {
  return (
    <AuthProvider cognito={cognito} store={authStore} api={api}>
      <Splash />
      <RouterProvider router={router} />
    </AuthProvider>
  );
}
