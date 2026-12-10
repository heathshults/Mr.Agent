import { render } from '@testing-library/react';
import React from 'react';
import base-layout-mui, { base-layout-muiProps } from './base-layout-mui';

describe('base-layout-mui', () => {
    const defaultProps: base-layout-muiProps = {};

    it('should render', () => {
        const props = { ...defaultProps };
        const { asFragment, queryByText } = render(<base-layout-mui {...props} />);

        expect(asFragment()).toMatchSnapshot();
        expect(queryByText('base-layout-mui')).toBeTruthy();
    });
});
