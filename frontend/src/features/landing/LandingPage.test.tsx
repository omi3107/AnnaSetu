import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { changeLanguage } from '../../i18n';
import { renderRoute, setViewportDesktop } from '../../test/renderRoute';

describe('LandingPage', () => {
  beforeEach(async () => {
    await changeLanguage('en');
    setViewportDesktop(true);
  });

  it('renders winter hero with mascot, CTAs, how-it-works, demo impact, roles, and footer', async () => {
    const { container } = renderRoute('/');

    expect(container.querySelector('.landing-hero__snow-canvas')).toBeInTheDocument();
    expect(screen.getByRole('img', { name: /AnnaSetu Mascot/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Donate Food/i })).toHaveAttribute('href', '/list');
    expect(screen.getByRole('link', { name: /Join as Volunteer/i })).toHaveAttribute('href', '/jobs');
    expect(screen.getByRole('link', { name: 'Explore Impact' })).toHaveAttribute('href', '/impact');

    // How it works 4 steps
    expect(screen.getByText('Donor lists surplus food')).toBeInTheDocument();
    expect(screen.getByText('Food safety is assessed')).toBeInTheDocument();
    expect(screen.getByText('Smart Site matching')).toBeInTheDocument();
    expect(screen.getByText('Volunteers collect and deliver')).toBeInTheDocument();

    // Clearly labelled demo impact statistics loaded via service layer
    expect(screen.getByText('Sample / Demo Data')).toBeInTheDocument();
    expect(await screen.findByText('18,420')).toBeInTheDocument();
    expect(screen.getByText('7,368 kg')).toBeInTheDocument();
    expect(screen.getByText('95%')).toBeInTheDocument();

    // Roles & sample stories & footer
    expect(screen.getByText('Donors')).toBeInTheDocument();
    expect(screen.getByText('Site In-charges')).toBeInTheDocument();
    expect(screen.getByText('Volunteers')).toBeInTheDocument();
    expect(screen.getByText('Organization Admins')).toBeInTheDocument();
    expect(screen.getByText('Sample Stories')).toBeInTheDocument();
    expect(screen.getByRole('contentinfo', { name: /Footer navigation/i })).toBeInTheDocument();
  });

  it('switches landing copy to Hindi when language changes', async () => {
    const user = userEvent.setup();
    renderRoute('/');

    await user.selectOptions(screen.getByRole('combobox', { name: 'Language' }), 'hi');
    expect(
      await screen.findByRole('heading', {
        level: 1,
        name: /शादी और उत्सवों का बचा हुआ खाना/i,
      }),
    ).toBeInTheDocument();
    expect(screen.getByText('सैंपल / डेमो डेटा')).toBeInTheDocument();
  });
});
