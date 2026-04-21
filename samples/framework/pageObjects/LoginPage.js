export const loginLocators = {
  usernameInput: '#user-name',
  passwordInput: '#password',
  loginButton: '#login-button',
  errorContainer: 'h3[data-test="error"]'
};

export class LoginPage {
  constructor(page) {
    this.page = page;
    this.locators = Object.fromEntries(Object.entries(loginLocators).map(([k, v]) => [k, this.page.locator(v)]));
  }

  async open(url = 'https://www.saucedemo.com/') {
    await this.page.goto(url);
  }
}
