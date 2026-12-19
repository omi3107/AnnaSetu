import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { changeLanguage } from '../i18n';
import { renderRoute, setViewportDesktop } from '../test/renderRoute';

describe('app routing and shells', () => {
  beforeEach(async () => {
    await changeLanguage('en');
    setViewportDesktop(false);
  });

  it('uses the mobile shell on narrow screens', () => {
    const { container } = renderRoute('/');
    expect(container.querySelector('[data-shell="mobile"]')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Welcome to AnnaSetu' })).toBeInTheDocument();
  });

  it('uses the desktop shell on wide screens', () => {
    setViewportDesktop(true);
    const { container } = renderRoute('/');
    expect(container.querySelector('[data-shell="desktop"]')).toBeInTheDocument();
  });

  it.each([
    ['/list', 'List food'],
    ['/offers', 'Offers'],
    ['/jobs', 'Jobs'],
    ['/site', 'My Site'],
    ['/impact', "Food rescued for Delhi's shelters"],
    ['/notifications', 'Alerts'],
    ['/account', 'Account and roles'],
  ])('routes %s to its feature screen', (path, title) => {
    renderRoute(path);
    expect(screen.getByRole('heading', { level: 1, name: title })).toBeInTheDocument();
  });

  it('shows not found for unknown paths', () => {
    renderRoute('/nope');
    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
  });

  it('navigates with the nav bar and switches every label to Hindi', async () => {
    const user = userEvent.setup();
    const { router } = renderRoute('/');
    await user.click(screen.getByRole('link', { name: 'Jobs' }));
    expect(router.state.location.pathname).toBe('/jobs');

    await user.selectOptions(screen.getByRole('combobox', { name: 'Language' }), 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: 'काम' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'मुख्य' })).toBeInTheDocument();
    expect(screen.queryByText('Jobs')).not.toBeInTheDocument();
  });
});
